# indice-skills

Índice local que elige solo las 3–5 skills que tocan para cada tarea de un agente de IA, en vez de cargarle la biblioteca entera en el contexto. Un solo fichero Python, sin dependencias, y pensado para tareas descritas en español.

> Probado en inesIA: puntuación técnica 8,5/10 · coste de la prueba: 0 € de gasto adicional · [entrada completa](https://inesia.cloud/blog/indice-de-skills/)

## El problema

Cuando un agente tiene muchas skills (archivos que le explican cómo hacer bien una cosa concreta), meterlas todas en cada tarea gasta tokens y además lo distrae: lee lo de diseño cuando toca publicar, y lo de vídeo cuando toca probar modelos. El catálogo crece, y el coste de contexto crece con él aunque la tarea sea pequeña.

## Qué hace

- Lee un catálogo JSON con tus piezas (`tipo`: `skill` o `dossier`, `nombre`, `ruta`, `bytes` y `cabecera`) y una tarea descrita en español.
- Detecta el tipo de tarea por frases y sinónimos en español (vídeo, diseño, publicar, probar modelos, radar de tendencias, posicionamiento web para IA, consejo de expertos, clasificar enlaces, código y ahorro de tokens), normalizando tildes y quitando palabras vacías.
- Puntúa cada skill por dominio, términos propios y coincidencia con su nombre y cabecera, y selecciona solo las 3–5 relevantes, con los dossiers asociados.
- Devuelve los motivos de cada elección, un workflow sugerido y las comprobaciones del tipo de tarea, para poder corregir la selección si se equivoca.
- Calcula cuántos bytes y tokens aproximados (bytes ÷ 4) cargaría la selección frente al catálogo completo, con el porcentaje de ahorro.
- Con `--json` devuelve lo mismo en formato estructurado, para que lo consuma otro agente. Opciones: `--catalogo`, `--min-skills`, `--max-skills` y `--max-dossiers`.
- Solo Python 3 estándar: sin instalar nada.

Límites honestos, medidos en la prueba:

- Funciona por palabras clave: si la tarea se describe mal, puede elegir mal. Por eso enseña sus motivos; en tareas delicadas conviene revisar la selección a mano antes de delegar.
- No hace al agente más rápido por sí solo: ahorra contexto y mejora el foco, no acelera la ejecución.
- Los perfiles de skill y dossier que trae el código son de ejemplo, con nombres genéricos que coinciden con `catalogo-ejemplo.json`. Para usarlo con tus skills, sustituye esos nombres por los tuyos en `PERFILES_SKILLS` y `PERFILES_DOSSIERS`; las skills que no tengan perfil se puntúan solo por coincidencia con su nombre y su cabecera.

## Uso

Con el catálogo de ejemplo que acompaña al repo:

```bash
python3 indice_skills.py --catalogo catalogo-ejemplo.json "Crear un Short y publicarlo en TikTok"
```

Salida resumida de ese ejemplo (catálogo de 5 piezas):

```text
[1] TIPOS DE TAREA DETECTADOS
  - publicar (Publicación en redes sociales)
  - video (Vídeo y producción audiovisual)

[2] SKILLS SELECCIONADAS (3)
  1. publicar-redes [principal]
  2. video [principal]
  3. diseno-web [apoyo]

[3] DOSSIERS ASOCIADOS (1)
  1. video
```

Después vienen el workflow sugerido, las comprobaciones y la comparativa de tokens frente al catálogo completo. Con un catálogo grande es donde se nota el ahorro: en la prueba, cargar todo eran unos 177.361 tokens y con el índice cada tarea cargó 12.545 de media.

Para usarlo con lo tuyo, crea tu `catalogo.json` junto al script (es la ruta por defecto) con una entrada por pieza:

```json
[
  {"tipo": "skill", "nombre": "video", "ruta": "skills/video/SKILL.md", "bytes": 9000, "cabecera": "# Vídeo\nGuion, encuadre, cámara, luz y montaje de Shorts."},
  {"tipo": "dossier", "nombre": "video", "ruta": "dossiers/video.md", "bytes": 12000, "cabecera": "# Dossier de vídeo\nHerramientas y métodos verificados de vídeo."}
]
```

`bytes` es el tamaño real del archivo y `cabecera` sus primeras líneas: con eso el índice estima el coste de contexto sin cargar el contenido entero.

## La prueba

Preparé la prueba el 2026-12-22 así: construí el índice con Antigravity en mi servidor, en una carpeta aislada, solo con Python estándar y sin instalar nada externo, con ayuda de inesIA para organizar el catálogo y las acciones. Después amplié el catálogo de prueba a 91 piezas (69 skills y 22 dossiers) y lancé 8 acciones reales de las que hago cada semana, midiendo los tokens que cargaría cada una con índice frente a cargar el catálogo entero:

| Acción | Ahorro de contexto |
|---|---:|
| Crear un Short comparando dos modelos de vídeo y publicarlo | 94,2 % |
| Diseñar una página con buen espaciado y contraste | 92,0 % |
| Probar un modelo chino contra uno de EE. UU. con rúbrica | 89,8 % |
| Radar semanal de tendencias de IA | 93,1 % |
| Posicionar mi web para que la citen las IA | 92,6 % |
| Crear un consejo de expertos para decidir la estrategia | 95,1 % |
| Publicar un vídeo en varias redes | 95,2 % |
| Mejorar mi método de trabajo y ahorrar tokens | 91,5 % |
| **Media (de 177.361 a 12.545 tokens)** | **92,9 %** |

Acertó la skill principal en 8 de 8 tareas. También repetí una tarea real completa con un agente, con y sin índice (planificar un Short comparando dos modelos de vídeo): sin índice tardó 21,5 s y con índice 25,4 s, parecido; pero con índice el plan incluyó las comprobaciones que me importan (coste y OK antes de generar, legibilidad en móvil, OK antes de publicar) y sin índice fue más genérico.

Coste de la prueba: 0 € de gasto adicional, sin API de pago. Puntuación técnica: **8,5/10**. La puntuación inesIA, que incluye mi valoración personal aparte de la técnica, todavía no la he cerrado.

La entrada completa, con gráficos y casos de uso, está en el blog: https://inesia.cloud/blog/indice-de-skills/ — y el recurso está en la categoría inesIA de Recursos: https://inesia.cloud/recursos/

Nota sobre esta versión: el motor es el de la prueba, pero los perfiles internos de mi catálogo se han sustituido por perfiles genéricos de ejemplo para que puedas adaptarlos a tus skills; mi catálogo interno no se publica.

## Origen

La idea llegó de un kit de vibecoding que vi en X, [monokernn/vibecoding-toolkit](https://github.com/monokernn/vibecoding-toolkit): un índice local que elige pocas skills antes de delegar la tarea a otro agente. No lo instalé ni copié sus prompts ni su código; adapté solo la idea y el código de este repo es creación propia de inesIA, construido con Antigravity en mi servidor.

## Licencia

MIT. La marca inesIA y los contenidos de inesia.cloud no están incluidos.
