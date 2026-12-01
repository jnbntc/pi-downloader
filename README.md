# pi-downloader

Un bot de Telegram para descargar y guardar archivos en un NAS. Le mandás un enlace o un archivo al chat y el bot se encarga de la descarga, el torrent o la extracción. Corre con Docker Compose e incluye Telegram Bot API local y qBittorrent.

## Funciones

- Documentos, videos y audios de Telegram, también cuando tienen un texto adjunto.
- Descargas de YouTube, Instagram, X/Twitter, TikTok, Reddit y Facebook mediante yt-dlp.
- Publicaciones con varios videos; cada trabajo conserva sus propios archivos.
- Videos completos convertidos a MP4 H.264/AAC para compartir por WhatsApp.
- Magnets, URLs `.torrent` y documentos `.torrent`.
- Extracción con 7zip, con validación de rutas, enlaces, cantidad de archivos y tamaños. Los `.tar.gz` se extraen completamente.
- `/status` y `/stats`: memoria, temperatura, discos, transferencias y workers.
- `/unzip /ruta/al/archivo` y `/extract /ruta/al/archivo`: rutas dentro de media o torrents.
- Cola persistente para multimedia y extracción, con recuperación después de un reinicio.

El acceso a cada red social depende de yt-dlp y de los permisos de la publicación. No incluye cookies para contenido que requiera iniciar sesión. Tampoco procesa fotos, notas de voz ni enlaces de descarga directa a archivos arbitrarios.

## Videos para WhatsApp

Los videos de redes sociales se convierten a MP4 con H.264 Baseline, YUV 4:2:0 y audio AAC estéreo cuando hay sonido. Se conserva la duración completa, sin dividirlos ni recortarlos. La salida es de hasta 1280 × 720 a 30 fps, mantiene la orientación y la proporción de imagen, y permite empezar la reproducción antes de descargar todo el archivo.

El original queda en `rrss/<id-de-trabajo>/originals/`. El MP4 convertido se guarda al lado y es el que recibís por Telegram, sin los metadatos descriptivos del original. Los videos que mandás como adjuntos se guardan tal como llegan.

Si el archivo resulta demasiado grande para WhatsApp, puede hacer falta comprimirlo o enviarlo como documento. La conversión comprueba el formato, la duración y el límite de envío de Telegram. Tiene un tiempo máximo de una hora por defecto (`VIDEO_TIMEOUT`) y necesita espacio para el original y la copia convertida.

## Configuración inicial

Necesitás Docker Compose, un token de BotFather, el API ID/API hash de tu aplicación de Telegram y una contraseña de qBittorrent. El bot corre como UID/GID 1000. Los ajustes `PUID` y `PGID` corresponden al contenedor de qBittorrent.

```sh
cp .env.example .env
chmod 600 .env
```

Completá `.env` con tus credenciales y los IDs numéricos autorizados. `ALLOWED_USER_IDS` y `ALLOWED_CHAT_IDS` admiten listas separadas por comas. Para un chat privado, ambos suelen contener el ID del usuario. Para grupos, se necesitan el ID del grupo y los IDs de las personas autorizadas. Sin IDs o credenciales requeridas, el bot no inicia.

Prepará los directorios según las rutas elegidas en `.env`. Con las rutas de ejemplo:

```sh
sudo install -d -m 775 -o 1000 -g 1000 data/media data/torrents data/workspace data/app-data/qbittorrent
sudo install -d -m 755 -o 101 -g 101 data/app-data/telegram-api data/workspace/telegram-cache
docker compose up -d telegram-api qbittorrent
```

Configurá en la WebUI de qBittorrent una contraseña fuerte que coincida con `QBIT_PASSWORD`. Desactivá las excepciones de autenticación para localhost y subredes. En una instalación nueva, la imagen puede informar una contraseña temporal en sus registros; no la publiques. El puerto web se limita a `127.0.0.1` por defecto. Podés acceder mediante un túnel SSH o ajustar `QBIT_BIND_IP` para tu red.

Después:

```sh
docker compose config --quiet
docker compose up -d --build orchestrator
docker compose ps
```

Mantené `.env` fuera de Git. `docker compose config` sin `--quiet` muestra las credenciales resueltas; evitá compartir esa salida.

## Directorios

Las rutas externas se eligen en `.env`. Dentro de los contenedores:

| Contenido | Orquestador | Otro contenedor |
|---|---|---|
| Archivos finales | `/data/media` | Telegram API: misma ruta, solo lectura |
| Torrents | `/data/torrents`, solo lectura | qBittorrent: `/downloads` |
| Trabajo temporal | `/data/workspace` | Temporal de Telegram: subdirectorio montado en `/tmp/telegram-bot-api` |
| Caché de Telegram | `/var/lib/telegram-bot-api`, solo lectura | Telegram API: misma ruta, lectura/escritura |

El bot publica copias completas con nombres únicos. Los archivos multimedia se guardan en `rrss/<id-de-trabajo>/`; las extracciones tienen destinos únicos y se publican mediante un renombrado atómico después de copiarse al disco final. Una copia interrumpida no se considera una extracción terminada. El código se monta solo para lectura y el bot no tiene acceso al socket de Docker.

## Límites y recuperación

Con los valores de `.env.example`, el bot procesa dos trabajos a la vez y admite 50 en espera. Cada publicación puede tener hasta 10 archivos. El límite por adjunto recibido es de 8 GB y el de envío a Telegram, de 2 GB. Las extracciones admiten hasta 10.000 archivos y 10 GB, con una comprobación de tamaño antes y después de extraer. Los tamaños están expresados en GB decimales.

La cola se guarda en `workspace/.pi-downloader`. Ese directorio contiene datos de los mensajes y debe quedar fuera del repositorio. Las descargas de multimedia y las extracciones pendientes se recuperan al reiniciar; las copias de adjuntos en curso no se reanudan. Si el bot se detiene justo después de enviar un archivo, puede repetir el envío al recuperar el trabajo.

El chequeo de salud comprueba que los workers estén activos y que el bot siga actualizando su marcador. Si el contenedor aparece como `unhealthy`, revisá los registros: Compose no lo reinicia automáticamente por ese estado.

## Pruebas

Para correr las pruebas locales necesitás Python 3.11, `7zz` o `7z`, FFmpeg y `ffprobe`:

```sh
python -m pip install -r orchestrator/requirements.txt
python -m unittest discover -s tests -v
```

Estas pruebas no se conectan a Telegram ni a redes sociales. Una levanta un servidor HTTP local para comprobar el transporte de navegador de `curl-cffi`. GitHub Actions las ejecuta y valida Compose.

Para probar la instalación en funcionamiento, este script envía archivos pequeños y descarga el contenido indicado en `URL_DE_PRUEBA`. Ajustá `--expected-videos` a la cantidad de videos que esperás recibir:

```sh
docker compose exec -T orchestrator python - --chat-id TU_ID --media-url URL_DE_PRUEBA --expected-videos 1 < scripts/functional_check.py
```

El otro script descarga un torrent de prueba de 64 KiB desde un servidor HTTP temporal dentro de Docker, comprueba sus bytes y elimina ese torrent. No usa peers públicos ni trackers externos:

```sh
docker compose exec -T orchestrator python - < scripts/torrent_check.py
```

Agregá `--chat-id TU_ID` para probar también la recepción de un `.torrent` con texto adjunto y de un magnet:

```sh
docker compose exec -T orchestrator python - --chat-id TU_ID < scripts/torrent_check.py
```

Los scripts simulan la entrada de mensajes, pero las transferencias, las respuestas del bot y las operaciones sobre archivos son reales. Para comprobar la recepción desde Telegram, mandá también `/status` y un archivo desde tu cliente. Las pruebas realizadas en el NAS están anotadas en [VALIDATION.md](VALIDATION.md).

## Mantenimiento

Si una red social deja de descargar, revisá las versiones de yt-dlp y curl-cffi en `orchestrator/requirements.txt`. El soporte de solicitudes de navegador está explicado en la [documentación de yt-dlp](https://github.com/yt-dlp/yt-dlp#impersonation). Podés ver los perfiles disponibles en tu instalación con:

```sh
docker compose exec -T orchestrator yt-dlp --list-impersonate-targets
```

Después de actualizar las dependencias y correr las pruebas, reconstruí el contenedor. Un reinicio por sí solo sigue usando las versiones anteriores:

```sh
docker compose up -d --build orchestrator
```

Para seguir los registros del bot:

```sh
docker compose logs -f orchestrator
```
