# Cambios

## Sin publicar

- Audio: colchón de 240 ms contra los cortes de red, sin descartar respuestas largas, y el micro sigue bajado `MIC_DUCK_HOLD_MS` tras cada frase para que el agente no se oiga a sí mismo. La página de estado cuenta los huecos.
- `AGENT_CONTEXT`: contexto fijo para el agente (variables dinámicas en ElevenLabs, metadatos en Vidiv).
- Primera instalación en una Raspberry Pi 5 real, con auricular USB y ElevenLabs.
- ElevenLabs: URL firmada lista de antemano, aviso si el formato de audio del agente no es PCM 16000 Hz, y prueba de una llamada entera contra un servidor falso con el SDK real.
- `--print-tools` imprime las acciones para declararlas como client tools del agente.
- ALSA con `plug`: los auriculares y tarjetas USB que solo ofrecen estéreo ya abren.
- Se fijan los paquetes de plataforma de Blinka para la Pi 5: sin ellos, el arranque se paraba a preguntar por la entrada estándar.

## 0.1.0 · 2026-11-04

Primera versión del kit, extraída de TeleTUP (la cabina de GAIA 2147).

- Dispositivo en Python para Raspberry Pi 5: audio con un hilo dueño de la tarjeta, Vidiv (LiveKit) y ElevenLabs con relevo automático y cortacircuitos, tonos de espera, interruptor por GPIO, teclado o automático, tira WS2812 por SPI, LCD 20x4 por I2C, reactor de reglas, registro de acciones con cupos, túnel saliente y página de estado de solo lectura.
- Worker de Cloudflare: servidor MCP (Streamable HTTP) y relé en un Durable Object; las tools reflejan las acciones que anuncia el dispositivo.
- Seis guías, tres ejemplos de experiencia, CI con tests de dispositivo y Worker.
