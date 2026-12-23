#!/usr/bin/env python3
"""Índice local de skills y dossiers para agentes de IA (solo Python stdlib).

Lee catalogo.json y, dada una tarea en español, selecciona entre 3 y 5 skills
relevantes junto con dossiers, workflow y checks asociados, calculando bytes y
tokens aproximados frente al catálogo completo.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

BYTES_POR_TOKEN = 4.0

STOPWORDS_ES = {
    "a", "al", "algo", "algun", "alguna", "algunas", "alguno", "algunos", "ante",
    "antes", "asi", "aun", "bajo", "bien", "cada", "casi", "como", "con", "contra",
    "cual", "cuando", "de", "del", "desde", "donde", "dos", "el", "ella", "ellas",
    "ello", "ellos", "en", "entre", "era", "es", "esa", "esas", "ese", "eso",
    "esos", "esta", "estaba", "estado", "estan", "estar", "estas", "este", "esto",
    "estos", "fue", "ha", "hacer", "hacia", "han", "hasta", "hay", "la", "las",
    "le", "les", "lo", "los", "mas", "me", "mi", "mis", "mucho", "muy", "nada",
    "ni", "no", "nos", "nuestra", "nuestro", "o", "os", "otra", "otras", "otro",
    "otros", "para", "pero", "poco", "por", "porque", "que", "quien", "se", "sea",
    "segun", "ser", "si", "siempre", "sin", "sobre", "solo", "son", "su", "sus",
    "tambien", "tan", "tanto", "te", "tener", "tiene", "toda", "todas", "todo",
    "todos", "tras", "tu", "tus", "un", "una", "unas", "uno", "unos", "usa",
    "usar", "uso", "va", "vamos", "ver", "vez", "y", "ya",
}

STOPWORDS_LEXICO = STOPWORDS_ES | {
    "ia", "ai", "nuevo", "nueva", "crear",
    "mejorar", "hacer", "buen", "buena", "puede", "pueden", "solo", "tipo",
}

# Tipos de tarea con frases y palabras clave/sinónimos en español (normalizados sin tildes).
DOMINIOS: dict[str, dict[str, Any]] = {
    "video": {
        "etiqueta": "Vídeo y producción audiovisual",
        "frases": [
            "hacer un video", "crear un video", "guion de video", "guion visual",
            "hoja de direccion", "direccion visual", "youtube shorts",
            "prompt de video", "prompts de video", "editar video", "generar video",
            "comparar modelos de video", "duelo en video",
            "estudio 3d", "animacion 3d", "three js", "grabar la prueba",
        ],
        "palabras": [
            "video", "videos", "short", "shorts", "reel", "reels", "guion", "guiones",
            "storyboard", "escena", "escenas", "kling", "veo", "higgsfield",
            "clip", "clips", "audiovisual", "animacion", "plano", "planos", "camara",
            "montaje", "subtitulos", "locucion", "narracion", "fotograma", "secuencia",
            "3d", "blender", "three", "ffmpeg", "render", "rig", "grabar",
            "grabacion", "remotion", "concat",
        ],
    },
    "diseno": {
        "etiqueta": "Diseño visual e interfaces",
        "frases": [
            "diseno web", "diseno visual", "no parezca hecho por ia", "anti generico",
            "se vea profesional", "interfaz de usuario", "modo oscuro", "claro oscuro",
            "iconos lineales", "pagina web", "landing page", "sistema de diseno",
            "identidad visual", "pulir diseno", "criticar diseno",
        ],
        "palabras": [
            "diseno", "disenar", "ui", "ux", "interfaz", "interfaces", "landing",
            "dashboard", "tarjeta", "tarjetas", "presentacion", "estetica", "visual",
            "maquetacion", "layout", "tipografia", "contraste", "paleta", "lucide",
            "iconos", "css", "html", "space", "portada", "miniatura", "imagen",
            "imagenes", "banner", "grafica", "grafico", "profesional", "plantilla",
        ],
    },
    "publicar": {
        "etiqueta": "Publicación en redes sociales",
        "frases": [
            "publicar en redes", "redes sociales", "subir a tiktok", "subir a instagram",
            "publicar short", "publicar video", "anuncio en redes", "preparar publicacion",
            "calendario editorial", "texto de publicacion", "descripcion de tiktok",
        ],
        "palabras": [
            "publicar", "publicacion", "publicaciones", "redes", "tiktok", "instagram",
            "threads", "twitter", "youtube", "linkedin", "copy", "descripcion",
            "anuncio", "difundir", "difusion", "lanzar", "subir", "postear", "post",
            "posts", "hashtags", "hilo", "carrusel", "portada",
        ],
    },
    "probar_modelo": {
        "etiqueta": "Pruebas y comparativas de modelos/herramientas IA",
        "frases": [
            "probar modelo", "probar modelos", "duelo de modelos", "comparar modelos",
            "sistema de pruebas", "prueba profunda", "merece la pena",
            "nota tecnica", "bateria de pruebas", "evaluar modelo", "evaluar herramienta",
            "review completa", "prueba practica", "comparativa de modelos",
        ],
        "palabras": [
            "probar", "prueba", "pruebas", "probador", "benchmark", "benchmarks",
            "duelo", "comparar", "comparativa", "evaluar", "evaluacion", "rubrica",
            "modelo", "modelos", "llm", "llms", "opus", "gpt", "claude", "sonnet",
            "kimi", "gemini", "deepseek", "qwen", "mistral", "review", "resena",
            "veredicto", "puntuacion", "testear", "test", "bateria", "calidad",
        ],
    },
    "radar": {
        "etiqueta": "Radar semanal y vigilancia de tendencias IA",
        "frases": [
            "radar semanal", "tendencias de ia", "tendencias ia", "ultimos 7 dias",
            "noticias de ia", "novedades de ia", "resumen semanal", "buscar en x",
            "investigar en x", "solo lectura", "lanzamientos de la semana",
        ],
        "palabras": [
            "radar", "tendencias", "trends", "novedades", "semanal", "noticias",
            "actualidad", "lanzamientos", "semana", "ecosistema", "vigilancia",
            "monitorizar", "seguimiento", "recopilacion", "resumen", "panorama",
            "descubrir", "explorar",
        ],
    },
    "posicionamiento_seo_ia": {
        "etiqueta": "Posicionamiento web para IA (SEO / GEO / agent-ready)",
        "frases": [
            "posicionamiento seo ia", "posicionamiento web", "posicionamiento ia",
            "posicionamiento para ia", "agent ready", "seo para ia", "auditoria seo",
            "auditoria web", "rastreadores ia", "buscadores ia", "robots txt",
            "llms txt", "datos estructurados", "sitio web propio",
            "chatgpt search", "optimizar web",
        ],
        "palabras": [
            "posicionamiento", "posicionar", "seo", "geo", "agent-ready", "rastreadores",
            "crawlers", "crawler", "sitemap", "schema", "indexacion",
            "indexar", "visibilidad", "buscadores", "perplexity", "metadatos",
            "web", "dominio", "pagina", "sitio", "trafico", "citable", "citacion",
        ],
    },
    "expertos": {
        "etiqueta": "Consejo de expertos y análisis estratégico",
        "frases": [
            "consejo de expertos", "lente experta", "panel de expertos",
            "comite de expertos", "distintas perspectivas", "analisis estrategico",
            "evaluar decision", "segunda opinion", "enfoque critico",
        ],
        "palabras": [
            "expertos", "experto", "lente", "lentes", "consejo", "panel", "comite",
            "perspectivas", "perspectiva", "criterio", "asesores", "asesoria",
            "opinion", "debate", "estrategia", "estrategico", "decision", "riesgos",
            "mentores", "perfiles", "diagnostico",
        ],
    },
    "clasificar_enlaces": {
        "etiqueta": "Clasificación y verificación de enlaces/repositorios",
        "frases": [
            "clasificar enlaces", "clasificacion de enlaces", "guardar enlaces",
            "verificar enlace", "verificar fuera de x", "hojas de calculo",
            "google sheets", "repositorios de github", "leer post de x",
            "hilo de x", "curar enlaces", "filtrar enlaces",
        ],
        "palabras": [
            "clasificar", "clasificacion", "enlaces", "enlace", "links", "link",
            "url", "urls", "repos", "repo", "repositorio", "repositorios", "github",
            "sheets", "hoja", "hojas", "curar", "curacion",
            "catalogar", "fichar", "bookmarks", "triage", "lector",
            "licencia", "licencias", "estrellas", "backlog",
        ],
    },
    "codigo": {
        "etiqueta": "Código, scripts y orquestación técnica",
        "frases": [
            "orquestacion de codigo", "escribir codigo", "script en python",
            "herramienta propia", "solo stdlib", "sin instalar nada",
            "registro de capacidades", "actualizar precios", "automatizar tarea",
            "desarrollo de software", "programar herramienta",
        ],
        "palabras": [
            "codigo", "programar", "programacion", "desarrollo", "desarrollar",
            "script", "scripts", "python", "cli", "api", "arquitectura",
            "orquestacion", "orquestar", "servidor", "ssh",
            "subagente", "subagentes", "bug", "debug", "refactor", "automatizar",
            "automatizacion", "tests", "pruebas", "versionar",
            "backend", "frontend", "herramienta", "bin", "indice",
        ],
    },
    "tokens": {
        "etiqueta": "Ahorro de tokens, enrutado de modelos y contexto",
        "frases": [
            "ahorrar tokens", "menos tokens", "optimizar tokens", "enrutado de modelos",
            "ventana de contexto", "compresion de contexto", "rotacion con traspaso",
            "por suscripcion", "antes que api", "sin gastar", "bajo coste",
            "controlar gasto", "indice local", "reducir contexto", "elegir modelo",
        ],
        "palabras": [
            "tokens", "token", "contexto", "compresion", "ahorrar", "ahorro",
            "coste", "costes", "costo", "precio", "precios", "presupuesto",
            "gasto", "gastar", "barato", "eficiente", "eficiencia", "suscripcion",
            "api", "enrutado", "enrutar", "multimodelo", "proveedor", "proveedores",
            "cuentas", "conexiones", "rotacion",
            "traspaso", "memoria", "autoaprendizaje", "automejora", "bytes",
        ],
    },
}

# Afinidad de cada skill con dominios (principales y secundarios) y términos propios.
# EJEMPLO: estos perfiles corresponden a los nombres de catalogo-ejemplo.json y a
# nombres genéricos habituales. Sustitúyelos por los nombres reales de tus skills;
# las skills que no aparezcan aquí se puntúan solo por coincidencia léxica con su
# nombre y su cabecera en el catálogo.
PERFILES_SKILLS: dict[str, dict[str, Any]] = {
    "video": {
        "principales": ["video"],
        "secundarios": ["diseno", "publicar"],
        "terminos_extra": ["kling", "veo", "short", "shorts", "storyboard", "escena", "guion"],
        "dossiers": ["video", "imagen"],
    },
    "diseno-web": {
        "principales": ["diseno"],
        "secundarios": ["posicionamiento_seo_ia", "video", "publicar"],
        "terminos_extra": ["design.md", "lucide", "anti-generico", "contraste", "landing", "dashboard", "ui", "ux"],
        "dossiers": ["diseno-web", "imagen"],
    },
    "publicar-redes": {
        "principales": ["publicar"],
        "secundarios": ["video", "diseno"],
        "terminos_extra": ["tiktok", "instagram", "threads", "youtube", "redes", "copy", "anuncio"],
        "dossiers": ["video", "imagen"],
    },
    "probar-modelos": {
        "principales": ["probar_modelo"],
        "secundarios": ["video", "tokens", "radar", "codigo"],
        "terminos_extra": ["duelo", "rubrica", "bateria", "benchmark", "review", "comparativa"],
        "dossiers": ["sistema-de-pruebas", "enrutado-modelos"],
    },
    "radar-tendencias": {
        "principales": ["radar"],
        "secundarios": ["clasificar_enlaces", "probar_modelo", "expertos"],
        "terminos_extra": ["tendencias", "semanal", "7 dias", "lanzamientos", "repositorios"],
        "dossiers": ["clasificacion-enlaces"],
    },
    "posicionamiento-ia": {
        "principales": ["posicionamiento_seo_ia"],
        "secundarios": ["diseno"],
        "terminos_extra": ["geo", "seo", "agent-ready", "robots.txt", "llms.txt", "rastreadores"],
        "dossiers": ["diseno-web"],
    },
    "consejo-expertos": {
        "principales": ["expertos"],
        "secundarios": ["radar", "probar_modelo", "diseno", "codigo"],
        "terminos_extra": ["consejo", "lente", "lentes", "perspectivas", "perfiles", "estrategia", "criterio"],
        "dossiers": ["indice"],
    },
    "clasificar-enlaces": {
        "principales": ["clasificar_enlaces"],
        "secundarios": ["radar", "tokens"],
        "terminos_extra": ["clasificar", "enlaces", "repositorios", "licencia", "catalogar"],
        "dossiers": ["clasificacion-enlaces", "indice"],
    },
    "ahorro-tokens": {
        "principales": ["tokens", "codigo"],
        "secundarios": ["probar_modelo", "radar"],
        "terminos_extra": ["compresion", "traspaso", "rotacion", "contexto", "indice", "ahorrar"],
        "dossiers": ["enrutado-modelos"],
    },
}

# Reglas de activación para dossiers: los de tipo "especifico" solo se cargan si
# hay coincidencia directa con su tema/entidad (evita inflar tokens con archivos grandes).
# EJEMPLO: nombres genéricos; adáptalos a los dossiers de tu catálogo.
PERFILES_DOSSIERS: dict[str, dict[str, Any]] = {
    "indice": {
        "modo": "general",
        "dominios": ["clasificar_enlaces", "expertos", "radar"],
        "gatillos": ["indice", "dossier", "dossiers", "metodo", "catalogo"],
    },
    "clasificacion-enlaces": {
        "modo": "general",
        "dominios": ["clasificar_enlaces", "radar"],
        "gatillos": ["clasificar", "enlaces", "sheets", "hojas", "github", "links"],
    },
    "diseno-web": {
        "modo": "general",
        "dominios": ["diseno", "posicionamiento_seo_ia"],
        "gatillos": ["web", "diseno", "interfaz", "ui", "ux", "landing", "geo", "seo", "lucide"],
    },
    "enrutado-modelos": {
        "modo": "general",
        "dominios": ["tokens", "probar_modelo", "codigo"],
        "gatillos": ["enrutado", "enrutar", "suscripcion", "api", "coste", "gasto", "tokens", "modelo", "barato"],
    },
    "imagen": {
        "modo": "general",
        "dominios": ["diseno", "video", "publicar"],
        "gatillos": ["imagen", "imagenes", "portada", "miniatura", "banner", "visual", "edicion"],
    },
    "sistema-de-pruebas": {
        "modo": "general",
        "dominios": ["probar_modelo"],
        "gatillos": ["probar", "prueba", "pruebas", "duelo", "rubrica", "benchmark", "evaluar", "modelo", "veredicto"],
    },
    "video": {
        "modo": "general",
        "dominios": ["video"],
        "gatillos": ["video", "short", "reel", "kling", "veo", "guion", "storyboard", "escena"],
    },
    # Ejemplo de dossier "especifico": grande o muy concreto, solo entra si la
    # tarea lo nombra de verdad.
    "precios-proveedores": {
        "modo": "especifico",
        "dominios": ["tokens", "codigo"],
        "gatillos": ["precios", "proveedor", "proveedores", "catalogo de precios", "tarifas"],
    },
}

WORKFLOWS_POR_DOMINIO: dict[str, list[str]] = {
    "video": [
        "Definir formato, duración, plataforma y objetivo del vídeo.",
        "Redactar hoja de dirección por escena y prompt maestro por modelo.",
        "Estimar puntos/coste del generador que se use y pedir OK antes de generar.",
        "Revisar acabado visual, legibilidad y ritmo en móvil.",
    ],
    "diseno": [
        "Fijar objetivo visual, jerarquía y tokens de estilo (p. ej. en un DESIGN.md).",
        "Aplicar iconos lineales, contraste calculado y reglas anti-genérico.",
        "Revisar versión móvil/escritorio y modo claro/oscuro antes de entregar.",
    ],
    "publicar": [
        "Adaptar pieza, titular, descripción y etiquetas a cada red objetivo.",
        "Presentar la pieza concreta y el texto exacto a la persona responsable para recabar su OK.",
        "Publicar red por red verificando incidencias conocidas de cada editor y confirmar enlaces.",
    ],
    "probar_modelo": [
        "Definir pregunta editorial, tipo de prueba y candidatos.",
        "Diseñar batería común y rúbrica justa en español con nota técnica separada del veredicto.",
        "Proponer vía (suscripción antes que API), coste estimado y tope, y esperar OK antes de ejecutar.",
        "Documentar resultados verificados y pedir OK expreso antes de publicar veredicto o puntuación.",
    ],
    "radar": [
        "Fijar ventana exacta de los últimos 7 días en la zona horaria del usuario.",
        "Recopilar señales en modo solo lectura y sin login, desde fuentes públicas.",
        "Verificar fuera de X cada repo, lanzamiento y cifra con enlace directo de esta corrida.",
        "Resumir hallazgos prioritarios y derivar enlaces útiles a clasificación.",
    ],
    "posicionamiento_seo_ia": [
        "Auditar accesibilidad técnica para rastreadores IA: robots.txt, sitemap, metadatos y llms.txt.",
        "Contrastar requisitos con documentación oficial vigente de cada operador.",
        "Priorizar mejoras GEO / agent-ready y alinear estructura visual/semántica.",
        "Verificar cambios en producción y anotar fecha de próxima revisión.",
    ],
    "expertos": [
        "Seleccionar 3-5 lentes expertas diversas por región y dominio.",
        "Construir cada lente solo con material público verificable (sin roleplay ni suplantación).",
        "Contrastar consensos, fricciones y puntos ciegos sobre la decisión o tema.",
        "Emitir síntesis accionable con opciones, riesgos y recomendación.",
    ],
    "clasificar_enlaces": [
        "Extraer contenido y enlaces reales sin login cuando la fuente lo permita.",
        "Verificar fuera de X: README, licencia, actividad, riesgos y si encaja sin instalar nada.",
        "Registrar en la hoja o catálogo destino y actualizar el dossier de especialidad.",
    ],
    "codigo": [
        "Decidir enfoque técnico y dónde se ejecuta: en local o en un servidor propio.",
        "Implementar en stdlib o dependencias revisadas, respetando límites legales y de seguridad.",
        "Ejecutar pruebas reproducibles con casos reales y verificar salidas.",
        "Versionar la capacidad verificada si forma parte de un registro de capacidades.",
    ],
    "tokens": [
        "Cargar únicamente las 3-5 skills y dossiers seleccionados por este índice para acotar contexto.",
        "Aplicar regla de enrutado: proponer vía recomendada (suscripción antes que API), alternativa y coste estimado.",
        "Vigilar tamaño/compresión de contexto y proponer rotación con traspaso si procede.",
    ],
}

CHECKS_TRANSVERSALES: list[str] = [
    "Nada externo instalado ni ejecutado sin revisión previa y OK expreso.",
    "Propuesta previa de coste/vía (suscripción antes que API) y OK antes de cualquier gasto.",
    "Datos, enlaces y métricas verificados en esta ejecución (sin cifras recordadas de memoria).",
]

CHECKS_POR_DOMINIO: dict[str, list[str]] = {
    "video": [
        "Hoja de dirección por escena y prompts adaptados a cada modelo.",
        "Estimación previa de puntos/coste y OK antes de generar clips.",
        "Respetar derechos de imagen/voz (sin clonaciones sin permiso).",
        "Comprobar legibilidad de texto/subtítulos y encuadre vertical en móvil.",
    ],
    "diseno": [
        "Superar lista anti-genérico (no parece plantilla automática de IA).",
        "Contraste suficiente, jerarquía tipográfica clara e iconos lineales consistentes.",
        "Verificación visual en móvil/escritorio y claro/oscuro.",
    ],
    "publicar": [
        "OK expreso de la persona responsable sobre la pieza concreta y el texto exacto.",
        "Verificar que el editor de cada red no recorte la primera letra ni trunque la descripción.",
        "Confirmar visibilidad, enlaces y formato final en cada red publicada.",
    ],
    "probar_modelo": [
        "Misma batería de prompts y rúbrica homogénea para todos los modelos/herramientas.",
        "Coste estimado, tope máximo y OK expreso antes de lanzar ejecuciones de pago.",
        "Nota técnica sobre 10 separada de la valoración editorial o personal.",
        "Nada se publica con puntuación o veredicto sin OK de la persona responsable.",
    ],
    "radar": [
        "Ventana exacta de 7 días (inicio y fin) declarada en la cabecera del informe.",
        "Modo solo lectura estricto: sin likes, follows, stars, retweets, bookmarks ni login.",
        "Enlace directo verificado en la corrida para cada repo, lanzamiento y cifra citada.",
    ],
    "posicionamiento_seo_ia": [
        "Reglas contrastadas con documentación oficial vigente de cada operador de rastreadores.",
        "Verificar robots.txt, códigos HTTP, metadatos y contenido citable sin bloqueos accidentales.",
        "Confirmar compatibilidad con agentes y registrar fecha de próxima revisión.",
    ],
    "expertos": [
        "3-5 lentes de dominios o regiones distintas elegidas sin pedir selección una a una.",
        "Solo material público verificable; sin roleplay ni suplantación de identidad.",
        "Conclusión clara con riesgos, disensos y siguiente paso concreto.",
    ],
    "clasificar_enlaces": [
        "Recurso verificado fuera de X con URL canónica, licencia y utilidad real.",
        "Columnas completas según la hoja o catálogo destino.",
        "Sin instalar repositorios externos directamente; documentar en dossier correspondiente.",
    ],
    "codigo": [
        "Sin binarios sin firmar ni dependencias no auditadas (preferir Python stdlib).",
        "Pruebas ejecutadas y salidas verificadas antes de cerrar la tarea.",
        "Respetar términos de servicio y vías legales (sin scraping ni login automatizado prohibido).",
        "Versionar (mayor.menor.parche) solo tras verificación real.",
    ],
    "tokens": [
        "Contexto acotado: cargar solo las skills y dossiers necesarios del índice.",
        "Priorizar suscripción frente a API y declarar alternativa + coste antes de gastar.",
        "Evaluar si el hilo acumula compresiones para proponer rotación con traspaso.",
    ],
}


def normalizar(texto: str) -> str:
    """Convierte a minúsculas y elimina tildes/diacríticos."""
    descompuesto = unicodedata.normalize("NFKD", texto.lower())
    sin_tildes = "".join(c for c in descompuesto if not unicodedata.combining(c))
    return sin_tildes


def tokenizar(texto: str) -> list[str]:
    """Extrae tokens alfanuméricos (permitiendo guiones internos y puntos de dominio)."""
    norm = normalizar(texto)
    crudos = re.findall(r"[a-z0-9]+(?:[-_.][a-z0-9]+)*", norm)
    tokens: list[str] = []
    for tok in crudos:
        tokens.append(tok)
        if "-" in tok or "_" in tok or "." in tok:
            for parte in re.split(r"[-_.]", tok):
                if parte:
                    tokens.append(parte)
    return tokens


def raiz_es(token: str) -> str:
    """Reducción ligera de sufijos y enclíticos en español para emparejar flexiones."""
    if len(token) <= 4:
        return token
    # Infinitivo con pronombre enclítico (p. ej. publicarlo -> publicar, probarlos -> probar)
    m_enc = re.match(r"^([a-z]{4,}(?:ar|er|ir))(?:lo|la|los|las|le|les|se|me|te|nos)$", token)
    if m_enc:
        token = m_enc.group(1)
    for suf in (
        "amientos", "imiento", "aciones", "iciones", "amiento", "izacion",
        "adores", "adoras", "acion", "icion", "ando", "iendo", "ados", "adas",
        "idos", "idas", "ar", "er", "ir", "es", "os", "as", "s",
    ):
        if token.endswith(suf) and len(token) - len(suf) >= 4:
            return token[: -len(suf)]
    return token


def bytes_a_tokens(num_bytes: int) -> int:
    """Estimación conservadora de tokens para Markdown en español (~4 bytes/token)."""
    if num_bytes <= 0:
        return 0
    return max(1, round(num_bytes / BYTES_POR_TOKEN))


def extraer_referencias_dossier(cabecera: str) -> set[str]:
    """Detecta nombres de dossiers referenciados explícitamente en la cabecera."""
    refs: set[str] = set()
    for match in re.findall(r"dossiers?/([a-zA-Z0-9_-]+)\.md", cabecera):
        refs.add(match)
    return refs


def analizar_dominios(tarea: str) -> list[dict[str, Any]]:
    """Puntúa los dominios/tipos de tarea detectados usando frases y sinónimos."""
    norm = normalizar(tarea)
    norm_espacios = re.sub(r"[^a-z0-9]+", " ", norm).strip()
    tokens = tokenizar(tarea)
    tokens_utiles = [t for t in tokens if t not in STOPWORDS_ES and (len(t) > 1 or t == "x")]
    tokens_set = set(tokens_utiles)
    raices_set = {raiz_es(t) for t in tokens_utiles}

    resultados: list[dict[str, Any]] = []
    for dom_id, cfg in DOMINIOS.items():
        score = 0.0
        coincidencias: list[str] = []

        for frase in cfg["frases"]:
            f_norm = re.sub(r"[^a-z0-9]+", " ", normalizar(frase)).strip()
            if f_norm and re.search(rf"(?:^|\s){re.escape(f_norm)}(?:$|\s)", norm_espacios):
                score += 4.5
                coincidencias.append(f'"{frase}"')

        vistas_raices: set[str] = set()
        for palabra in cfg["palabras"]:
            p_norm = normalizar(palabra)
            p_raiz = raiz_es(p_norm)
            if p_raiz in vistas_raices:
                continue
            if p_norm in tokens_set:
                score += 2.2
                coincidencias.append(palabra)
                vistas_raices.add(p_raiz)
            elif len(p_norm) >= 5 and p_raiz in raices_set:
                score += 1.5
                coincidencias.append(f"{palabra}*")
                vistas_raices.add(p_raiz)

        if score > 0:
            resultados.append(
                {
                    "id": dom_id,
                    "etiqueta": cfg["etiqueta"],
                    "puntuacion": round(score, 2),
                    "coincidencias": coincidencias[:8],
                }
            )

    resultados.sort(key=lambda d: (-d["puntuacion"], d["id"]))
    return resultados


def puntuar_lexico(
    tokens_tarea: list[str],
    raices_tarea: set[str],
    entrada: dict[str, Any],
) -> tuple[float, list[str]]:
    """Calcula coincidencia léxica directa contra nombre, ruta y cabecera del catálogo."""
    nombre_tokens = {
        t for t in tokenizar(entrada["nombre"]) if t not in STOPWORDS_LEXICO and not t.isdigit()
    }
    cabecera_tokens = {
        t
        for t in tokenizar(entrada.get("cabecera", ""))
        if t not in STOPWORDS_LEXICO and not t.isdigit() and len(t) > 1
    }
    cabecera_raices = {raiz_es(t) for t in cabecera_tokens}

    score = 0.0
    hits: list[str] = []
    vistos: set[str] = set()

    for tok in tokens_tarea:
        if tok in vistos or tok in STOPWORDS_LEXICO or tok.isdigit():
            continue
        if len(tok) <= 1 and tok != "x":
            continue
        vistos.add(tok)

        if tok in nombre_tokens:
            score += 4.5
            hits.append(f"nombre:{tok}")
        elif tok in cabecera_tokens:
            score += 1.2
            hits.append(f"cabecera:{tok}")
        else:
            r = raiz_es(tok)
            if len(tok) >= 5 and r in cabecera_raices and r in raices_tarea:
                score += 0.7
                hits.append(f"cabecera:{tok}*")

    return min(score, 12.0), hits[:6]


def seleccionar_recursos(
    tarea: str,
    catalogo: list[dict[str, Any]],
    min_skills: int = 3,
    max_skills: int = 5,
    max_dossiers: int = 4,
) -> dict[str, Any]:
    """Selecciona 3-5 skills, dossiers asociados, workflow, checks y métricas."""
    skills_cat = [e for e in catalogo if e.get("tipo") == "skill"]
    dossiers_cat = [e for e in catalogo if e.get("tipo") == "dossier"]

    min_s = max(1, min(min_skills, len(skills_cat)))
    max_s = max(min_s, min(max_skills, len(skills_cat)))

    dominios = analizar_dominios(tarea)
    mapa_dominios = {d["id"]: d["puntuacion"] for d in dominios}

    norm_tarea = re.sub(r"[^a-z0-9]+", " ", normalizar(tarea)).strip()
    tokens_tarea = [
        t for t in tokenizar(tarea) if t not in STOPWORDS_ES and (len(t) > 1 or t == "x")
    ]
    tokens_set = set(tokens_tarea)
    raices_set = {raiz_es(t) for t in tokens_tarea}

    # 1) Puntuar todas las skills
    skills_puntuadas: list[dict[str, Any]] = []
    for entrada in skills_cat:
        nombre = entrada["nombre"]
        perfil = PERFILES_SKILLS.get(nombre, {})
        score = 0.0
        motivos: list[str] = []

        for dom in perfil.get("principales", []):
            if dom in mapa_dominios:
                aporte = mapa_dominios[dom] * 1.15
                score += aporte
                motivos.append(f"dominio principal:{dom} (+{aporte:.1f})")

        for dom in perfil.get("secundarios", []):
            if dom in mapa_dominios:
                aporte = mapa_dominios[dom] * 0.40
                score += aporte
                motivos.append(f"dominio apoyo:{dom} (+{aporte:.1f})")

        extras_hit: list[str] = []
        extras_raices: set[str] = set()
        for ext in perfil.get("terminos_extra", []):
            ext_norm = re.sub(r"[^a-z0-9]+", " ", normalizar(ext)).strip()
            ext_raiz = raiz_es(ext_norm) if " " not in ext_norm else ext_norm
            if ext_raiz in extras_raices:
                continue
            if " " in ext_norm:
                if re.search(rf"(?:^|\s){re.escape(ext_norm)}(?:$|\s)", norm_tarea):
                    score += 3.0
                    extras_hit.append(ext)
                    extras_raices.add(ext_raiz)
            elif ext_norm in tokens_set or (len(ext_norm) >= 5 and ext_raiz in raices_set):
                score += 1.6
                extras_hit.append(ext)
                extras_raices.add(ext_raiz)
        if extras_hit:
            motivos.append(f"claves:{', '.join(extras_hit[:4])}")

        lex_score, lex_hits = puntuar_lexico(tokens_tarea, raices_set, entrada)
        if lex_score > 0:
            score += lex_score * 0.75
            motivos.append(f"texto:{', '.join(lex_hits[:3])}")

        skills_puntuadas.append(
            {
                "entrada": entrada,
                "puntuacion": round(score, 2),
                "motivos": motivos,
                "refs_dossier": extraer_referencias_dossier(entrada.get("cabecera", "")),
            }
        )

    # Orden estable: mayor puntuación, y a igualdad priorizar skills transversales útiles.
    orden_desempate = {
        "ahorro-tokens": 0,
        "consejo-expertos": 1,
        "probar-modelos": 2,
        "diseno-web": 3,
        "radar-tendencias": 4,
        "posicionamiento-ia": 5,
        "video": 6,
        "publicar-redes": 7,
        "clasificar-enlaces": 8,
    }
    skills_puntuadas.sort(
        key=lambda s: (-s["puntuacion"], orden_desempate.get(s["entrada"]["nombre"], 99))
    )

    # Selección de 3 a 5 skills: mantener las claramente relevantes y completar hasta min_s.
    top_score = skills_puntuadas[0]["puntuacion"] if skills_puntuadas else 0.0
    umbral = max(2.5, top_score * 0.22) if top_score > 0 else 0.1

    seleccionadas_skills: list[dict[str, Any]] = []
    for item in skills_puntuadas:
        if len(seleccionadas_skills) >= max_s:
            break
        if item["puntuacion"] >= umbral:
            nivel = "principal" if item["puntuacion"] >= max(3.5, top_score * 0.55) else "complementaria"
            seleccionadas_skills.append({**item, "nivel": nivel})

    # Garantizar mínimo min_s (por defecto 3)
    nombres_sel = {s["entrada"]["nombre"] for s in seleccionadas_skills}
    if len(seleccionadas_skills) < min_s:
        for item in skills_puntuadas:
            if len(seleccionadas_skills) >= min_s:
                break
            if item["entrada"]["nombre"] in nombres_sel:
                continue
            motivos = list(item["motivos"])
            if not motivos:
                motivos.append("apoyo transversal (cierre/criterio)")
            seleccionadas_skills.append({**item, "motivos": motivos, "nivel": "apoyo"})
            nombres_sel.add(item["entrada"]["nombre"])

    # 2) Puntuar dossiers asociados
    dossiers_referenciados: dict[str, list[str]] = {}
    for sk in seleccionadas_skills:
        sk_nombre = sk["entrada"]["nombre"]
        sk_peso = 1.0 if sk["nivel"] == "principal" else 0.45
        asociados = set(PERFILES_SKILLS.get(sk_nombre, {}).get("dossiers", [])) | sk["refs_dossier"]
        for d_nombre in asociados:
            dossiers_referenciados.setdefault(d_nombre, []).append(f"{sk_nombre}:{sk_peso}")

    dossiers_puntuados: list[dict[str, Any]] = []
    for entrada in dossiers_cat:
        nombre = entrada["nombre"]
        perfil = PERFILES_DOSSIERS.get(nombre, {"modo": "general", "dominios": [], "gatillos": []})
        modo = perfil.get("modo", "general")
        score = 0.0
        motivos = []

        # Comprobación de gatillos específicos/directos
        gatillos_hit: list[str] = []
        for g in perfil.get("gatillos", []):
            g_norm = re.sub(r"[^a-z0-9]+", " ", normalizar(g)).strip()
            if " " in g_norm:
                if re.search(rf"(?:^|\s){re.escape(g_norm)}(?:$|\s)", norm_tarea):
                    gatillos_hit.append(g)
                    score += 5.0
            elif g_norm in tokens_set or (len(g_norm) >= 5 and raiz_es(g_norm) in raices_set):
                gatillos_hit.append(g)
                score += 2.6

        if gatillos_hit:
            motivos.append(f"claves:{', '.join(gatillos_hit[:4])}")

        lex_score, lex_hits = puntuar_lexico(tokens_tarea, raices_set, entrada)
        if lex_score > 0:
            peso_lex = 0.9 if modo == "especifico" else 0.7
            score += lex_score * peso_lex
            motivos.append(f"texto:{', '.join(lex_hits[:3])}")

        # Para dossiers "especifico" (archivos fechados o muy grandes),
        # exigimos coincidencia real de gatillos o nombre; si coinciden, reciben bonus de especificidad.
        if modo == "especifico":
            tiene_nombre_directo = any(
                h.startswith("nombre:") and len(h.split(":", 1)[1]) >= 3 for h in lex_hits
            )
            if not gatillos_hit and not tiene_nombre_directo:
                continue
            score += 6.0
            motivos.append("coincidencia específica")
            for dom in perfil.get("dominios", []):
                if dom in mapa_dominios:
                    score += mapa_dominios[dom] * 0.45
                    motivos.append(f"dominio:{dom}")
        else:
            for dom in perfil.get("dominios", []):
                if dom in mapa_dominios:
                    aporte = mapa_dominios[dom] * 0.55
                    score += aporte
                    motivos.append(f"dominio:{dom}")

            if nombre in dossiers_referenciados:
                refs = dossiers_referenciados[nombre]
                bonus = sum(float(r.split(":")[1]) * 2.4 for r in refs)
                skills_ref = [r.split(":")[0] for r in refs]
                score += bonus
                motivos.append(f"asociado a:{', '.join(skills_ref)}")

        # Penalización suave a archivos enormes si no tienen coincidencia directa muy fuerte
        if entrada["bytes"] > 25000 and not gatillos_hit:
            score *= 0.65

        if score >= 3.2:
            dossiers_puntuados.append(
                {
                    "entrada": entrada,
                    "puntuacion": round(score, 2),
                    "motivos": motivos,
                }
            )

    dossiers_puntuados.sort(key=lambda d: (-d["puntuacion"], d["entrada"]["bytes"]))
    seleccionados_dossiers = dossiers_puntuados[:max_dossiers]

    # 3) Construir workflow y checks por tipo de tarea
    dominios_activos = [d["id"] for d in dominios[:3]]
    if not dominios_activos:
        dominios_activos = ["expertos", "tokens"]

    workflow: list[str] = []
    vistos_pasos: set[str] = set()
    for dom_id in dominios_activos:
        for paso in WORKFLOWS_POR_DOMINIO.get(dom_id, []):
            if paso not in vistos_pasos:
                workflow.append(paso)
                vistos_pasos.add(paso)
    workflow.append("Cerrar registrando aprendizajes o versión si hubo mejora verificada.")

    checks: dict[str, list[str]] = {"transversales": list(CHECKS_TRANSVERSALES)}
    for dom_id in dominios_activos:
        if dom_id in CHECKS_POR_DOMINIO:
            checks[dom_id] = list(CHECKS_POR_DOMINIO[dom_id])

    # 4) Métricas de bytes y tokens aproximados frente al catálogo completo
    bytes_cat_skills = sum(e["bytes"] for e in skills_cat)
    bytes_cat_dossiers = sum(e["bytes"] for e in dossiers_cat)
    bytes_cat_total = bytes_cat_skills + bytes_cat_dossiers

    bytes_sel_skills = sum(s["entrada"]["bytes"] for s in seleccionadas_skills)
    bytes_sel_dossiers = sum(d["entrada"]["bytes"] for d in seleccionados_dossiers)
    bytes_sel_total = bytes_sel_skills + bytes_sel_dossiers

    ahorro_bytes = max(0, bytes_cat_total - bytes_sel_total)
    pct_cargado = round((bytes_sel_total / bytes_cat_total) * 100, 1) if bytes_cat_total else 0.0
    pct_ahorro = round((ahorro_bytes / bytes_cat_total) * 100, 1) if bytes_cat_total else 0.0

    def serializar_item(item: dict[str, Any], incluir_nivel: bool = False) -> dict[str, Any]:
        e = item["entrada"]
        obj: dict[str, Any] = {
            "nombre": e["nombre"],
            "ruta": e["ruta"],
            "bytes": e["bytes"],
            "tokens_aprox": bytes_a_tokens(e["bytes"]),
            "puntuacion": item["puntuacion"],
            "motivos": item["motivos"],
        }
        if incluir_nivel:
            obj["nivel"] = item["nivel"]
        return obj

    return {
        "tarea": tarea,
        "tipos_tarea": dominios[:4]
        if dominios
        else [
            {
                "id": "general",
                "etiqueta": "Tarea general (sin dominio específico fuerte)",
                "puntuacion": 0.0,
                "coincidencias": [],
            }
        ],
        "skills": [serializar_item(s, incluir_nivel=True) for s in seleccionadas_skills],
        "dossiers": [serializar_item(d) for d in seleccionados_dossiers],
        "workflow": workflow,
        "checks": checks,
        "metricas": {
            "estimacion_bytes_por_token": BYTES_POR_TOKEN,
            "catalogo_completo": {
                "num_skills": len(skills_cat),
                "num_dossiers": len(dossiers_cat),
                "num_total": len(catalogo),
                "bytes_skills": bytes_cat_skills,
                "bytes_dossiers": bytes_cat_dossiers,
                "bytes_total": bytes_cat_total,
                "tokens_aprox_total": bytes_a_tokens(bytes_cat_total),
            },
            "seleccionado": {
                "num_skills": len(seleccionadas_skills),
                "num_dossiers": len(seleccionados_dossiers),
                "num_total": len(seleccionadas_skills) + len(seleccionados_dossiers),
                "bytes_skills": bytes_sel_skills,
                "tokens_aprox_skills": bytes_a_tokens(bytes_sel_skills),
                "bytes_dossiers": bytes_sel_dossiers,
                "tokens_aprox_dossiers": bytes_a_tokens(bytes_sel_dossiers),
                "bytes_total": bytes_sel_total,
                "tokens_aprox_total": bytes_a_tokens(bytes_sel_total),
            },
            "ahorro": {
                "bytes": ahorro_bytes,
                "tokens_aprox": max(0, bytes_a_tokens(bytes_cat_total) - bytes_a_tokens(bytes_sel_total)),
                "porcentaje_cargado": pct_cargado,
                "porcentaje_ahorro": pct_ahorro,
            },
        },
    }


def formatear_legible(res: dict[str, Any]) -> str:
    """Genera una salida clara y compacta para terminal."""
    lineas: list[str] = []
    sep = "=" * 76
    lineas.append(sep)
    lineas.append(f"TAREA: {res['tarea']}")
    lineas.append(sep)

    lineas.append("\n[1] TIPOS DE TAREA DETECTADOS")
    for t in res["tipos_tarea"]:
        coinc = f" -> {', '.join(t['coincidencias'])}" if t["coincidencias"] else ""
        lineas.append(f"  - {t['id']} ({t['etiqueta']}) [score: {t['puntuacion']}]{coinc}")

    lineas.append(f"\n[2] SKILLS SELECCIONADAS ({len(res['skills'])})")
    for i, sk in enumerate(res["skills"], 1):
        motivos = " | ".join(sk["motivos"]) if sk["motivos"] else "-"
        lineas.append(
            f"  {i}. {sk['nombre']} [{sk['nivel']}, score {sk['puntuacion']}] "
            f"— {sk['bytes']:,} B (~{sk['tokens_aprox']:,} tok)"
        )
        lineas.append(f"     Ruta: {sk['ruta']}")
        lineas.append(f"     Motivos: {motivos}")

    lineas.append(f"\n[3] DOSSIERS ASOCIADOS ({len(res['dossiers'])})")
    if not res["dossiers"]:
        lineas.append("  (Ningún dossier adicional necesario para esta tarea)")
    else:
        for i, dos in enumerate(res["dossiers"], 1):
            motivos = " | ".join(dos["motivos"]) if dos["motivos"] else "-"
            lineas.append(
                f"  {i}. {dos['nombre']} [score {dos['puntuacion']}] "
                f"— {dos['bytes']:,} B (~{dos['tokens_aprox']:,} tok)"
            )
            lineas.append(f"     Ruta: {dos['ruta']}")
            lineas.append(f"     Motivos: {motivos}")

    lineas.append("\n[4] WORKFLOW SUGERIDO")
    for i, paso in enumerate(res["workflow"], 1):
        lineas.append(f"  {i}. {paso}")

    lineas.append("\n[5] CHECKS POR TIPO DE TAREA")
    for grupo, items in res["checks"].items():
        titulo = "Transversales" if grupo == "transversales" else DOMINIOS.get(grupo, {}).get("etiqueta", grupo)
        lineas.append(f"  * {titulo}:")
        for chk in items:
            lineas.append(f"      [ ] {chk}")

    m = res["metricas"]
    cat = m["catalogo_completo"]
    sel = m["seleccionado"]
    aho = m["ahorro"]

    lineas.append("\n[6] COSTE DE CONTEXTO (estimación ~4 bytes/token)")
    lineas.append(
        f"  - Skills seleccionadas ({sel['num_skills']}/{cat['num_skills']}):   "
        f"{sel['bytes_skills']:>9,} B  (~{sel['tokens_aprox_skills']:>6,} tokens)"
    )
    lineas.append(
        f"  - Dossiers asociados  ({sel['num_dossiers']}/{cat['num_dossiers']}):   "
        f"{sel['bytes_dossiers']:>9,} B  (~{sel['tokens_aprox_dossiers']:>6,} tokens)"
    )
    lineas.append(
        f"  - TOTAL SELECCIONADO  ({sel['num_total']}/{cat['num_total']}):  "
        f"{sel['bytes_total']:>9,} B  (~{sel['tokens_aprox_total']:>6,} tokens) [{aho['porcentaje_cargado']}%]"
    )
    lineas.append(
        f"  - CATÁLOGO COMPLETO   ({cat['num_total']}/{cat['num_total']}):  "
        f"{cat['bytes_total']:>9,} B  (~{cat['tokens_aprox_total']:>6,} tokens)"
    )
    lineas.append(
        f"  - AHORRO ESTIMADO:            "
        f"{aho['bytes']:>9,} B  (~{aho['tokens_aprox']:>6,} tokens) [{aho['porcentaje_ahorro']}% ahorrado]"
    )

    return "\n".join(lineas)


def cargar_catalogo(ruta: Path) -> list[dict[str, Any]]:
    if not ruta.exists():
        raise FileNotFoundError(f"No se encontró el catálogo en: {ruta}")
    with ruta.open("r", encoding="utf-8") as fh:
        datos = json.load(fh)
    if not isinstance(datos, list):
        raise ValueError("catalogo.json debe contener una lista JSON de entradas.")
    return datos


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Índice local de skills y dossiers para agentes de IA (solo Python stdlib)."
    )
    parser.add_argument(
        "tarea",
        nargs="+",
        help="Descripción de la tarea en español.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="salida_json",
        help="Devuelve la selección y métricas en formato JSON.",
    )
    parser.add_argument(
        "--catalogo",
        type=Path,
        default=Path(__file__).resolve().parent / "catalogo.json",
        help="Ruta al archivo catalogo.json (por defecto, junto al script).",
    )
    parser.add_argument(
        "--min-skills",
        type=int,
        default=3,
        help="Número mínimo de skills a seleccionar (por defecto: 3).",
    )
    parser.add_argument(
        "--max-skills",
        type=int,
        default=5,
        help="Número máximo de skills a seleccionar (por defecto: 5).",
    )
    parser.add_argument(
        "--max-dossiers",
        type=int,
        default=4,
        help="Número máximo de dossiers asociados a seleccionar (por defecto: 4).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    tarea = " ".join(args.tarea).strip()
    if not tarea:
        print("Error: debes indicar una tarea en español.", file=sys.stderr)
        return 2

    try:
        catalogo = cargar_catalogo(args.catalogo)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Error al cargar catálogo: {exc}", file=sys.stderr)
        return 1

    resultado = seleccionar_recursos(
        tarea=tarea,
        catalogo=catalogo,
        min_skills=args.min_skills,
        max_skills=args.max_skills,
        max_dossiers=args.max_dossiers,
    )

    if args.salida_json:
        print(json.dumps(resultado, ensure_ascii=False, indent=2))
    else:
        print(formatear_legible(resultado))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
