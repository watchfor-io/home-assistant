"""Spanish strings (writes translations/es.json; keys must mirror English).

Home Assistant terms followed (HA frontend 20261125.5 + core 2026.12.2, language "es"):
  Settings → Configuración (panel.config) · Devices & services → Dispositivos y servicios
  Add integration → Añadir integración · Configure → Configurar · Reconfigure → Reconfigurar
  Submit → Enviar (config_flow.submit) · Skip and finish → Saltar y terminar (config_flow.finish_skip)
  Repairs → Reparaciones · Backups → Copias de seguridad · System health → Salud del sistema
  Floors → Plantas · Labels → Etiquetas · Dashboard → Panel de control · Sidebar → barra lateral
  Online / Offline → En línea / Sin conexión · Paused → En pausa · Unavailable → No disponible
  Conversation agent → Agente de conversación · API key → Clave API · Probe → Sonda
  Device automations: Triggers → Disparadores · "Triggers when" → Se dispara cuando · For at least → Durante al menos
  Disk usage → Uso de disco · Duration → Duración · binary_sensor problem off → OK
WatchFor words: monitor → monitor, watch → vigilancia (verb: vigilar), heartbeat → latido,
incident → incidente, acknowledge → reconocer, resolve → resolver, uptime → disponibilidad,
alert → aviso / avisar. Voice: tú, as Home Assistant's Spanish. Quotes: «…».
"""

from translation_tools import write_language

entry_fields = {
    "config_entry_id": {
        "name": "Organización de WatchFor",
        "description": "Solo hace falta si Home Assistant está conectado a más de una organización de WatchFor.",
    }
}
device_field = {
    "name": "Monitor",
    "description": "El monitor de WatchFor (dispositivo) sobre el que actuar.",
}
monitor_id_field = {
    "name": "ID del monitor",
    "description": "ID del monitor de WatchFor, si no eliges un dispositivo.",
}
incident_field = {
    "name": "ID del incidente",
    "description": "El número del incidente. Las automatizaciones lo obtienen del evento `watchfor_incident` (`trigger.event.data.incident_id`).",
}
status_states = {
    "up": "Operativo",
    "degraded": "Degradado",
    "down": "Caído",
    "paused": "En pausa",
    "unknown": "Desconocido",
}
event_states = {
    "incident_opened": "Abierto",
    "incident_acknowledged": "Reconocido",
    "incident_resolved": "Resuelto",
}
reason = {"reason": {"name": "Motivo"}}
alive_description = "Te avisa desde fuera en pocos minutos si Home Assistant deja de funcionar, se va la luz o se cae internet. Los reinicios planificados nunca generan avisos."
system_health_description = "Avisa cuando hay actualizaciones pendientes desde hace 2 semanas, reparaciones pendientes o una integración que no se carga."
ignore_orphaned_description = "Los dispositivos de una integración deshabilitada, no cargada o eliminada se quedan «No disponible» para siempre: son restos, no dispositivos que se hayan desconectado."
ai_advanced = {
    "advanced": {
        "name": "Avanzado: todas las herramientas de WatchFor",
        "data": {
            "prepare_mcp": "Preparar el inicio de sesión de WatchFor para el cliente MCP"
        },
        "data_description": {
            "prepare_mcp": "Conecta el servidor MCP propio de WatchFor ({mcp_url}) mediante la integración Model Context Protocol de Home Assistant. **Cuidado:** la IA de Home Assistant recibe entonces todas las herramientas de WatchFor con los permisos de tu cuenta, incluido borrar monitores, reglas de alerta y páginas de estado. Home Assistant no frena estas herramientas ni pide confirmación, y cualquiera que hable con ese asistente, también por voz, puede usarlas. Home Assistant prepara el inicio de sesión; después añades esa integración y pegas la dirección."
        },
    }
}
created_tail = "Los avisos llegan por los mismos canales que tus notificaciones de WatchFor (por defecto, por correo electrónico). En el [panel de WatchFor]({dashboard_url}) puedes añadir Slack, Telegram, Discord, ntfy u otro de los 16 tipos de canal. [Qué sale de tu casa]({privacy_url}).\n\nSi ahora Home Assistant te pide poner nombre a los dispositivos y elegir áreas, puedes pulsar directamente **Saltar y terminar**."

S = {
    "config": {
        "flow_title": "WatchFor: {name}",
        "step": {
            "user": {
                "title": "Conectar WatchFor",
                "description": "WatchFor vigila tu casa desde fuera: si Home Assistant deja de funcionar, se va la luz o se cae internet, te llega un aviso igualmente. Además, trae tus monitores de WatchFor a Home Assistant.\n\n¿Aún no tienes cuenta? Al iniciar sesión puedes crear una gratis.",
                "menu_options": {
                    "oauth": "Iniciar sesión con WatchFor (o crear una cuenta gratuita)",
                    "api_key": "Usar una clave API",
                },
                "menu_option_descriptions": {
                    "oauth": "Recomendado. Abre watchfor.io: inicias sesión o te registras, autorizas el acceso y vuelves directamente aquí.",
                    "api_key": "Pega una clave de WatchFor → Settings → API keys.",
                },
            },
            "auth": {
                "title": "Iniciar sesión en WatchFor",
                "description": "Se abre una ventana de WatchFor. Inicia sesión (o crea una cuenta gratuita) y autoriza el acceso de Home Assistant. Después vuelves directamente aquí.",
            },
            "api_key": {
                "title": "Pega tu clave API",
                "description": "Crea una clave en WatchFor: [Settings → API keys]({keys_url}). Elige el permiso **Read + write** para que Home Assistant pueda crear sus monitores de latido y reconocer incidentes.\n\n¿No tienes cuenta de WatchFor? [Crea una gratis]({signup_url}).",
                "data": {"api_key": "Clave API"},
                "data_description": {
                    "api_key": "Empieza por wf_live_. Solo se guarda en Home Assistant y no se vuelve a mostrar."
                },
                "sections": {
                    "advanced": {
                        "name": "Avanzado",
                        "data": {"server": "Servidor de WatchFor"},
                        "data_description": {
                            "server": "Deja el valor predeterminado (watchfor.io) salvo que uses otro servidor de WatchFor."
                        },
                    }
                },
            },
            "read_only": {
                "title": "Esta clave solo puede leer",
                "description": "Con una clave de solo lectura verás tus monitores de WatchFor en Home Assistant, pero WatchFor no podrá vigilar esta casa (para eso hace falta una clave con el permiso **Read + write**) y acciones como reconocer incidentes no funcionarán.\n\nPuedes [crear una clave de escritura]({keys_url}) y cambiarla más adelante desde ⋮ → Reconfigurar en la integración. ¿Continuar con solo lectura?",
            },
            "organization": {
                "title": "¿Qué organización?",
                "description": "Tu cuenta de WatchFor pertenece a varias organizaciones. Elige la que debe usar esta casa.",
                "data": {"organization": "Organización"},
            },
            "package": {
                "title": "¿Qué debe vigilar WatchFor?",
                "description": "Ya está todo marcado: pulsa **Enviar** y empieza la monitorización. Puedes cambiarlo cuando quieras en Configurar.\n\n**Tu casa desde internet:** {outside}\n**Detectado en esta casa:** {found}; {batteries}.\n**Plan:** {plan} — {used} de {limit} monitores en uso (libres: {free_slots}). Cada vigilancia de abajo usa un monitor.\n\nSolo sale de tu casa lo que elijas, y solo como un motivo breve cuando algo va mal ([qué sale de tu casa]({privacy_url})).",
                "data": {
                    "alive": "Este Home Assistant está en línea",
                    "backups": "Copias de seguridad",
                    "device_health": "Salud de dispositivos",
                    "system_health": "Salud del sistema",
                    "zigbee": "Coordinador Zigbee",
                    "suggestions": "Vigilar también esto desde fuera",
                    "check_reachable": "Comprobar si mi Home Assistant es accesible desde internet",
                    "show_monitors": "Mostrar mis monitores y servidores de WatchFor en Home Assistant",
                    "sidebar_dashboard": "Mostrar WatchFor en la barra lateral",
                    "monitor_scope": "Qué monitores",
                },
                "data_description": {
                    "alive": alive_description,
                    "backups": "Avisa cuando falla una copia de seguridad automática o no se completa ninguna en 3 días. Solo viene marcado si las copias de seguridad automáticas están configuradas (Configuración › Sistema › Copias de seguridad); si no, avisaría de inmediato.",
                    "device_health": "Avisa cuando se desconectan dispositivos (no disponibles durante 15 min) o una batería baja del 20 %.",
                    "system_health": system_health_description,
                    "zigbee": "Un solo aviso cuando el puente de Zigbee2MQTT o ZHA se detiene durante 2 minutos, en lugar de uno por cada dispositivo Zigbee.",
                    "suggestions": "Vigilancias ya preparadas para los sensores que hemos encontrado. Cada una es un monitor de WatchFor.",
                    "check_reachable": "Envía una vez tu dirección de internet a las sondas de WatchFor para probarla. Déjalo sin marcar si prefieres no hacerlo.",
                    "show_monitors": "Cada monitor se convierte en un dispositivo con un sensor de problema, un evento de incidente, un interruptor de pausa y un botón «Comprobar ahora».",
                    "sidebar_dashboard": "Añade un panel de control de WatchFor a la barra lateral. Se crea solo; puedes editarlo u ocultarlo como cualquier panel de control.",
                    "monitor_scope": "Tu organización tiene {monitors} monitores. Para que Home Assistant siga siendo rápido, muestra solo los monitores con la etiqueta home-assistant (los problemas de todos los monitores siguen apareciendo en la tarjeta y los sensores de WatchFor).",
                },
                "sections": {
                    "advanced": {
                        "name": "Avanzado",
                        "data": {
                            "device_integrations": "Salud de dispositivos vigila los dispositivos de",
                            "ignore_orphaned": "Ignorar los dispositivos de integraciones que no se están ejecutando",
                            "extra_tags": "Etiquetas adicionales",
                        },
                        "data_description": {
                            "device_integrations": "Desmarca las integraciones que no te interesen, p. ej., una que vayas a eliminar.",
                            "ignore_orphaned": ignore_orphaned_description,
                            "extra_tags": "Se añaden a cada monitor creado aquí, p. ej., para agrupar varias casas.",
                        },
                    }
                },
            },
            "outside": {
                "title": "Tu casa desde internet",
                "description": "{result}",
                "data": {
                    "outside_checks": "Comprobar desde fuera mi dirección de acceso remoto"
                },
                "data_description": {
                    "outside_checks": "Una comprobación HTTPS cada 5 minutos y una comprobación de caducidad del certificado desde {region}, la región de sondas más cercana a ti. Usa 2 monitores."
                },
            },
            "reauth_confirm": {
                "title": "Volver a iniciar sesión en WatchFor",
                "description": "La sesión de WatchFor de {organization} ha caducado. Vuelve a iniciar sesión para que los monitores en Home Assistant sigan al día. (Mientras tanto, Home Assistant ha seguido enviando sus latidos a WatchFor.)",
            },
        },
        "progress": {
            "analyze": "Revisando tu plan, tus dispositivos y si Home Assistant es accesible desde internet… (unos segundos)",
        },
        "error": {
            "invalid_server": "Usa una dirección https:// (http sin cifrar solo para un servidor en este mismo equipo).",
            "invalid_auth": "Esa clave no funciona. Comprueba que has copiado la clave completa y que no se ha revocado.",
            "cannot_connect": "No se puede conectar con WatchFor. Comprueba la conexión a internet de Home Assistant y vuelve a intentarlo.",
            "plan_limit": "Monitores necesarios: {needed}; libres en tu plan: {free_slots}. Desmarca algunas opciones o mejora el plan.",
            "unknown": "Algo ha fallado de forma inesperada. Vuelve a intentarlo.",
        },
        "abort": {
            "already_configured": "Esta organización de WatchFor ya está conectada.",
            "reauth_successful": "Has vuelto a iniciar sesión. Todo funciona de nuevo con normalidad.",
            "reconfigure_successful": "Guardado.",
            "wrong_organization": "Esa clave o cuenta pertenece a otra organización de WatchFor. Usa una de la organización que conectaste al principio.",
            "oauth_unavailable": "El inicio de sesión con WatchFor no está disponible ahora mismo. Usa una clave API.",
            "no_organization": "Tu cuenta de WatchFor aún no tiene ninguna organización. Termina el registro en watchfor.io y vuelve a añadir la integración.",
            "cannot_connect": "No se puede conectar con WatchFor. Vuelve a intentarlo dentro de un minuto.",
            "user_rejected_authorize": "No has autorizado el acceso en WatchFor. Vuelve a intentarlo o usa una clave API.",
            "oauth_error": "El inicio de sesión en WatchFor no ha funcionado. Vuelve a intentarlo o usa una clave API.",
            "oauth_failed": "El inicio de sesión en WatchFor no ha funcionado. Vuelve a intentarlo o usa una clave API.",
            "oauth_unauthorized": "WatchFor no ha aceptado el inicio de sesión. Vuelve a intentarlo o usa una clave API.",
            "oauth_timeout": "WatchFor ha tardado demasiado en responder. Vuelve a intentarlo o usa una clave API.",
            "authorize_url_timeout": "WatchFor ha tardado demasiado en responder. Vuelve a intentarlo o usa una clave API.",
            "no_url_available": "Home Assistant no conoce su propia dirección, así que el inicio de sesión no puede volver aquí. Usa una clave API.",
            "missing_configuration": "El inicio de sesión con WatchFor no está configurado. Usa una clave API.",
            "missing_credentials": "El inicio de sesión con WatchFor no está configurado. Usa una clave API.",
            "oauth_implementation_unavailable": "El inicio de sesión con WatchFor no está disponible ahora mismo. Usa una clave API.",
        },
        "create_entry": {
            "created": "WatchFor ya vigila tu casa. Creado en WatchFor:\n{created}\n\n"
            + created_tail,
            "created_partial": "WatchFor ya vigila tu casa. Creado en WatchFor:\n{created}\n\nNo creado:\n{failed}\n\n"
            + created_tail,
            "default": "WatchFor está conectado.",
        },
    },
    "options": {
        "step": {
            "init": {
                "title": "WatchFor",
                "menu_options": {
                    "add_watch": "Añadir una vigilancia",
                    "manage_watches": "Editar o quitar vigilancias",
                    "sensor_groups": "Grupos de sensores: los evalúa WatchFor",
                    "presets": "Vigilancias integradas (en línea, copias de seguridad, dispositivos, sistema, Zigbee)",
                    "devices": "Salud de dispositivos y Zigbee",
                    "monitors": "Monitores que se muestran en Home Assistant",
                    "ai": "Conectar asistentes de IA",
                    "advanced": "Configuración avanzada",
                },
                "menu_option_descriptions": {
                    "add_watch": "Un aviso desde fuera cuando algo va mal en casa: una fuga de agua, una puerta que se queda abierta, un congelador que no enfría.",
                    "manage_watches": "Cambia la regla de una vigilancia o quítala.",
                    "sensor_groups": "Las vigilancias que WatchFor evalúa con los valores de tus sensores y qué sensores envía Home Assistant.",
                    "presets": "Activa o desactiva las vigilancias ya preparadas.",
                    "devices": "Qué integraciones vigila Salud de dispositivos, restos que ignorar, coordinadores Zigbee.",
                    "monitors": "Qué monitores de WatchFor se convierten aquí en dispositivos, y el panel de control de la barra lateral.",
                    "ai": "Pregunta a un asistente de IA «¿Qué se ha caído?» o deja que reconozca incidentes.",
                    "advanced": "Tiempos, umbrales, dispositivos ignorados y qué pasa al eliminar la integración.",
                },
            },
            "add_watch": {
                "title": "Añadir una vigilancia",
                "description": "Elige cualquier cosa de tu casa (entidades, dispositivos, áreas, plantas o etiquetas) e indica a WatchFor cuándo debe avisar. WatchFor avisa desde fuera, así que funciona aunque tu teléfono no pueda conectar con casa. Las personas, los teléfonos y los sensores de ubicación solo se incluyen si los eliges uno a uno.",
                "data": {
                    "name": "Nombre",
                    "target": "Qué vigilar",
                    "integration": "Solo entidades de esta integración",
                    "condition": "Avisar cuando",
                },
                "data_description": {
                    "name": "Se muestra en los avisos, p. ej., «Congelador demasiado caliente».",
                    "target": "Las áreas, plantas, etiquetas y dispositivos incluyen sus entidades, también las que añadas más adelante.",
                    "integration": "Opcional, p. ej., mqtt para dispositivos de Zigbee2MQTT.",
                    "condition": "Qué se considera un problema.",
                },
            },
            "watch_details": {
                "title": "Configuración de la condición",
                # QA 0.7.1: how urgent is set in WatchFor per group (describe.py).
                "description": "{urgency}",
                "data": {
                    "below_value": "Por debajo de",
                    "above_value": "Por encima de",
                    "state": "Estado",
                    "value": "Valor",
                    "attribute": "Atributo",
                    "for_minutes": "Dura al menos",
                    "stale_hours": "Sin informar durante más de",
                    "stale_basis": "Cuenta como señal de vida",
                },
                "data_description": {
                    "below_value": "Un número en la unidad de la propia entidad, p. ej., 20 para 20 %.",
                    "above_value": "Un número en la unidad de la propia entidad, p. ej., -12 para un congelador.",
                    "state": "Elige el estado tal como lo muestra la entidad: para una puerta, Abierto o Cerrado.",
                    "value": "El valor del atributo que debe generar el aviso.",
                    "attribute": "Tal como aparece en Atributos, en los detalles de la entidad.",
                    "for_minutes": "Ignora los cambios momentáneos: solo avisa si dura al menos este tiempo.",
                    "stale_basis": "Qué indica que la entidad sigue viva.",
                },
            },
            "watch_schedule": {
                "title": "Hora límite diaria",
                # QA 0.7.1: how urgent is set in WatchFor per group (describe.py).
                "description": "{urgency}",
                "data": {
                    "deadline": "Hora límite (cada día)",
                    "trigger": "Qué tiene que ocurrir",
                    "for_minutes": "Margen tras la hora límite",
                },
                "data_description": {
                    "deadline": "En la zona horaria de Home Assistant.",
                    "trigger": "Se ejecuta una de las automatizaciones elegidas, lo que has elegido cambia de estado o se dispara un evento personalizado.",
                    "for_minutes": "WatchFor avisa este número de minutos después de la hora límite si aún no ha ocurrido.",
                },
            },
            "watch_event": {
                "title": "¿Qué evento?",
                "data": {"event_type": "Tipo de evento"},
                "data_description": {
                    "event_type": "El event_type que dispara tu automatización o script, p. ej., backup_finished."
                },
            },
            "watch_state_to": {
                "title": "¿Qué estado?",
                "data": {"state": "Estado al que tiene que llegar"},
                "data_description": {"state": "Déjalo vacío si vale cualquier cambio."},
            },
            "watch_confirm": {
                "title": "¿Es correcto?",
                "description": "**{preview}**\n\nAhora mismo esta vigilancia cubre {count}. Al guardar se crea un monitor de WatchFor.",
            },
            "watch_confirm_private": {
                "title": "¿Es correcto?",
                "description": "**{preview}**\n\nAhora mismo esta vigilancia cubre {count}. Al guardar se crea un monitor de WatchFor.\n\n🔒 Esta vigilancia incluye una persona, un teléfono o un sensor de ubicación. WatchFor solo sabe que la regla se ha cumplido, nunca dónde está nadie.",
            },
            "sensor_groups": {
                "title": "Grupos de sensores: los evalúa WatchFor",
                "description": "WatchFor evalúa estas vigilancias con los grupos de sensores configurados en WatchFor (fuga de agua, humo, baterías, dispositivos sin conexión…). Home Assistant envía los valores de los sensores indicados —cada pocos minutos, y los cambios de fugas, humo, gas y CO al momento— y ya no evalúa estas vigilancias por sí mismo. Cada nombre abre las reglas de esa vigilancia en WatchFor.\n\n{watches}\n\nSe envía de cada sensor: nombre, ID de entidad (salvo que lo desactives en la configuración avanzada), área, tipo, valor o estado, unidad y cuándo cambió. Sensores de movimiento, ocupación, presencia y otros sin un valor que merezca enviarse: solo si están en línea. Nunca se envía: atributos, personas, teléfonos, lugares. [Qué sale de tu casa]({privacy_url})",
            },
            "manage_watches": {
                "title": "Editar o quitar una vigilancia",
                "data": {"watch": "Vigilancia", "action": "Qué hacer"},
            },
            "presets": {
                "title": "Vigilancias integradas",
                "data": {
                    "alive": "Este Home Assistant está en línea",
                    "backups": "Copias de seguridad",
                    "device_health": "Salud de dispositivos",
                    "system_health": "Salud del sistema",
                    "zigbee": "Coordinador Zigbee",
                    "remove_mode": "Al desactivar una",
                },
                "data_description": {
                    "alive": alive_description,
                    "backups": "Avisa cuando falla una copia de seguridad automática o no se completa ninguna en 3 días. Requiere copias de seguridad automáticas (Configuración › Sistema › Copias de seguridad).",
                    "device_health": "Avisa cuando se desconectan dispositivos o una batería se está agotando (límites en Configuración avanzada).",
                    "system_health": system_health_description,
                    "zigbee": "Un solo aviso cuando el puente de Zigbee2MQTT o ZHA se detiene durante 2 minutos; así, Salud de dispositivos no enumera cada dispositivo Zigbee.",
                    "remove_mode": "Qué pasa con el monitor de WatchFor de una vigilancia que desactivas.",
                },
            },
            "devices": {
                "title": "Salud de dispositivos y Zigbee",
                "description": "Salud de dispositivos informa de dos cosas: **dispositivos que se desconectan** (siguen sin estar disponibles) y **baterías bajas**. Elige las integraciones para cada una; los números indican cuántos dispositivos tiene aquí cada integración. En instalaciones nuevas, los teléfonos (Mobile App) quedan fuera de la comprobación de baterías: que un teléfono se quede sin batería es normal. Las integraciones deshabilitadas o eliminadas se ignoran automáticamente.",
                "data": {
                    "scope_quick": "Selección rápida",
                    "battery_integrations": "Baterías bajas: comprobar las baterías de",
                    "device_integrations": "Dispositivos sin conexión: vigilar los dispositivos de",
                    "ignore_orphaned": "Ignorar los dispositivos de integraciones que no se están ejecutando",
                    "ignore_media_devices": "No considerar sin conexión los televisores, altavoces y consolas",
                    "coordinators": "Coordinadores Zigbee que vigilar",
                },
                "data_description": {
                    "scope_quick": "«Mantener las listas de abajo» usa lo que hayas marcado; las demás opciones sustituyen ambas listas al enviar.",
                    "battery_integrations": "Solo cuentan las integraciones que también estén marcadas arriba. Las integraciones que añadas más adelante también se comprueban.",
                    "device_integrations": "Las integraciones que añadas más adelante también se vigilan.",
                    "ignore_orphaned": ignore_orphaned_description,
                    "ignore_media_devices": "Suelen estar apagados. Siguen apareciendo en los detalles de Salud de dispositivos como «no contado».",
                    "coordinators": "Los usa la vigilancia Coordinador Zigbee (Vigilancias integradas). Un ZHA que no ha arrancado ni una vez desde que se inició Home Assistant no se cuenta: de eso informa Salud del sistema.",
                },
            },
            "monitors": {
                "title": "Monitores que se muestran en Home Assistant",
                "description": "Mostrar menos monitores mantiene Home Assistant rápido. Los problemas de todos los monitores siguen llegando a la tarjeta de WatchFor y a los sensores de la organización.",
                "data": {
                    "monitor_scope": "Mostrar",
                    "monitor_tags": "Etiquetas",
                    "show_hosts": "Mostrar servidores (hosts)",
                    "sidebar_dashboard": "Mostrar WatchFor en la barra lateral",
                    "monitors_visible_to": "Quién ve los monitores y los incidentes",
                },
                "data_description": {
                    "monitor_tags": "Se usan al mostrar solo los monitores con etiquetas.",
                    "sidebar_dashboard": "El panel de control de WatchFor que añadió esta integración. Al desactivarlo se elimina ese panel; los paneles de control que hayas creado tú nunca se tocan.",
                    "monitors_visible_to": "Solo administradores: los demás usuarios de Home Assistant y los asistentes de voz solo ven el estado de tu hogar (las vigilancias y su estado) en la tarjeta de WatchFor, el panel de la barra lateral y Assist, y el registro y los eventos de incidentes no nombran ningún monitor. Home Assistant no puede ocultar entidades a algunos usuarios, así que los dispositivos de WatchFor siguen visibles para todos: cada monitor y servidor que se muestra aquí, y la organización con su nombre, sus recuentos, sus eventos de incidentes y su calendario de mantenimiento. «Ninguno» arriba quita los monitores y los servidores.",
                },
            },
            "ai": {
                "title": "Conectar asistentes de IA",
                "description": "**Ya funciona:** tu asistente de IA ({agents}) puede leer WatchFor. Pregúntale «¿Qué se ha caído?» o «¿Funciona mi web?». Para que pueda reconocer incidentes, iniciar un mantenimiento o crear vigilancias, activa **Permitir que Assist haga cambios** en la configuración avanzada. Aun así, solo los administradores de Home Assistant pueden hacerlo, y el asistente pregunta antes.",
                "sections": ai_advanced,
            },
            "ai_no_agent": {
                "title": "Conectar asistentes de IA",
                "description": "Aún no hay ningún agente de conversación con IA. Añade uno (OpenAI, Google Gemini, Anthropic, Ollama…) en Configuración › Dispositivos y servicios, permítele controlar Home Assistant y pregúntale «¿Qué se ha caído?». Assist, el asistente integrado de Home Assistant sin IA, no entiende estas preguntas.",
                "sections": ai_advanced,
            },
            "advanced": {
                "title": "Configuración avanzada",
                "data": {
                    "assist_actions": "Permitir que Assist haga cambios",
                    "voice_acknowledge": "Permitir reconocer incidentes por voz",
                    "report_ok_items": "Incluir en los informes los sensores sin problemas",
                    "send_entity_ids": "Enviar los ID de entidad con los valores de los sensores",
                    "poll_interval": "Consultar WatchFor cada",
                    "silence_minutes": "Avisar cuando Home Assistant lleve en silencio",
                    "restart_grace_minutes": "Un reinicio planificado puede durar hasta",
                    "unavailable_minutes": "Un dispositivo se da por desaparecido tras",
                    "include_unknown": "Contar también «Desconocido» como desaparecido",
                    "battery_threshold": "Límite de batería baja",
                    "exclude_entities": "Ignorar estas entidades",
                    "exclude_devices": "Ignorar estos dispositivos",
                    "update_days": "Las actualizaciones pueden esperar",
                    "backup_max_age_hours": "Avisar cuando la última copia de seguridad tenga más de",
                    "extra_tags": "Etiquetas adicionales en los monitores creados aquí",
                    "remove_mode": "Al eliminar esta integración",
                },
                "data_description": {
                    "assist_actions": "Permite que un asistente de IA reconozca incidentes, inicie un mantenimiento y cree vigilancias cuando se lo pida un administrador de Home Assistant. Pregunta antes de actuar, pero un texto de WatchFor podría engañarlo, así que actívalo solo si lo necesitas. Desactivado: solo puede leer WatchFor.",
                    "voice_acknowledge": "Los asistentes de voz no saben quién habla, así que por defecto solo pueden leer WatchFor. Actívalo para que también puedan reconocer incidentes, y nada más.",
                    "report_ok_items": "Cada informe a WatchFor enumera los sensores vigilados que tienen un problema; si lo activas, también enumera los que están bien (nombre, área, estado), hasta 10 KB. Desactivado: solo problemas y recuentos.",
                    "send_entity_ids": "Solo para las vigilancias que evalúa WatchFor (grupos de sensores): los informes incluyen el ID de entidad de cada sensor (p. ej. binary_sensor.kitchen_leak), útil para el soporte. Desactivado: solo una clave que no se puede rastrear (los nombres se siguen enviando).",
                    "poll_interval": "Cada cuánto pregunta Home Assistant a WatchFor si hay novedades (cada 60 s ≈ 1–2 peticiones por minuto).",
                    "silence_minutes": "La vigilancia «Home Assistant en línea» avisa cuando WatchFor no recibe nada durante este tiempo. Con estos ajustes y tu plan, WatchFor avisa tras unos {alive_detect} min sin contacto.",
                    "restart_grace_minutes": "La espera más larga tras un reinicio. Un reinicio planificado abre una ventana de mantenimiento de esta duración, para que no genere avisos; termina en cuanto Home Assistant vuelve. Las comprobaciones evalúan en cuanto vuelven todos los dispositivos que estaban en línea, a más tardar tras este tiempo.",
                    "unavailable_minutes": "Salud de dispositivos da un dispositivo por desaparecido cuando sigue sin estar disponible durante este tiempo.",
                    "include_unknown": "Algunas integraciones muestran «Desconocido» en lugar de «No disponible» cuando un dispositivo ha desaparecido.",
                    "battery_threshold": "Salud de dispositivos avisa cuando una batería baja de este valor.",
                    "exclude_entities": "Nunca cuentan para Salud de dispositivos ni para Salud del sistema.",
                    "exclude_devices": "Nunca cuentan para Salud de dispositivos, p. ej., un dispositivo que desenchufaste a propósito.",
                    "update_days": "Salud del sistema avisa cuando una actualización lleva esperando más de este tiempo.",
                    "backup_max_age_hours": "La vigilancia Copias de seguridad avisa cuando la última copia de seguridad automática correcta supera esta antigüedad.",
                    "extra_tags": "Se añaden a cada monitor de WatchFor que crea este Home Assistant, p. ej., para agrupar varias casas.",
                    "remove_mode": "Qué pasa con los monitores de WatchFor que creó este Home Assistant.",
                },
            },
        },
        "error": {
            "attribute_private": "Los atributos de ubicación (latitud, dirección, …) no se pueden vigilar: saldrían de tu casa.",
            "target_required": "Elige al menos una entidad, dispositivo, área, planta, etiqueta o integración.",
            "plan_limit": "A tu plan de WatchFor no le queda ningún monitor libre. Quita una vigilancia o mejora el plan.",
            "forbidden": "WatchFor lo ha rechazado: esta clave o cuenta no puede crear monitores (necesita acceso de escritura).",
            "cannot_connect": "No se puede conectar con WatchFor. Vuelve a intentarlo.",
        },
        "abort": {
            "ai_done": "No ha cambiado nada. Las herramientas de WatchFor siguen disponibles para tu asistente de IA.",
            "mcp_ready": "Listo. Ahora añade la integración Model Context Protocol (Configuración › Dispositivos y servicios › Añadir integración, o [este enlace]({start_url})), pega {mcp_url}, elige **WatchFor** cuando te pida credenciales y autoriza el acceso. Después actívala en la configuración de tu agente de conversación.",
            "mcp_failed": "No se pudo preparar el inicio de sesión: {error}",
            "not_loaded": "WatchFor no está funcionando ahora mismo (comprueba la conexión), así que no se pueden cambiar las vigilancias.",
        },
    },
    "selector": {
        "device_scope_quick": {
            "options": {
                "keep": "Mantener las listas de abajo",
                "only_mqtt": "Solo MQTT (Zigbee2MQTT)",
                "none": "Ninguna (ni dispositivos sin conexión ni baterías)",
                "all": "Todas las integraciones",
            }
        },
        "monitors_visible_to": {
            "options": {
                "everyone": "Todos",
                "admins": "Solo administradores",
            }
        },
        "monitor_scope": {
            "options": {
                "all": "Todos los monitores",
                "tags": "Solo monitores con estas etiquetas",
                "none": "Ninguno",
            }
        },
        "condition": {
            "options": {
                "below": "un número baje de…",
                "above": "un número supere…",
                "state_is": "el estado sea…",
                "state_not": "el estado no sea…",
                "unavailable": "no esté disponible o su estado sea desconocido",
                "stale": "deje de informar",
                "attribute_is": "un atributo sea igual a…",
                "happens_by": "algo no haya ocurrido antes de una hora fija cada día",
            }
        },
        "stale_basis": {
            "options": {
                "last_reported": "Cualquier informe (aunque repita el valor)",
                "last_updated": "Cualquier actualización",
                "last_changed": "Un cambio de valor",
            }
        },
        "trigger": {
            "options": {
                "state": "Lo que he elegido cambia de estado",
                "automation": "Se ejecuta una de las automatizaciones elegidas",
                "event": "Se dispara un evento personalizado",
            }
        },
        "watch_action": {
            "options": {
                "edit": "Editar",
                "remove_delete": "Quitar y eliminar su monitor de WatchFor",
                "remove_pause": "Quitar y pausar su monitor de WatchFor (conserva el historial)",
                "remove_keep": "Quitar y conservar el monitor de WatchFor",
            }
        },
        "remove_mode": {
            "options": {
                "delete": "Eliminar los monitores que creó",
                "pause": "Pausarlos (conserva el historial)",
                "keep": "Dejarlos funcionando",
            }
        },
    },
    "entity": {
        "binary_sensor": {
            "monitor_problem": {
                "name": "Estado",
                "state_attributes": {
                    "status": {"name": "Estado en WatchFor", "state": status_states},
                    "maintenance": {"name": "En mantenimiento"},
                    "last_check_failed": {
                        "name": "Última comprobación fallida (sin confirmar)"
                    },
                    "reason": {"name": "Motivo"},
                    "incident_id": {"name": "Incidente"},
                    "incident_url": {"name": "Incidente en WatchFor"},
                    "since": {"name": "Desde"},
                    "severity": {
                        "name": "Gravedad",
                        "state": {"critical": "Crítico", "warning": "Advertencia"},
                    },
                    "locations": {"name": "Ubicaciones con fallo"},
                    "last_incident_id": {"name": "Último incidente"},
                    "last_incident_reason": {"name": "Motivo del último incidente"},
                    "last_incident_since": {"name": "Inicio del último incidente"},
                    "last_incident_resolved_at": {"name": "Último incidente resuelto"},
                },
            },
            "host_online": {
                "name": "En línea",
                "state_attributes": {
                    "status": {
                        "name": "Estado en WatchFor",
                        "state": {
                            "online": "En línea",
                            "stale": "Con retraso",
                            "offline": "Sin conexión",
                            "never": "Nunca ha informado",
                        },
                    }
                },
            },
            "organization_problem": {"name": "Estado general"},
            "watch": {"state_attributes": reason},
            "watch_alive": {
                "name": "Home Assistant en línea",
                "state_attributes": reason,
            },
            "watch_backups": {
                "name": "Copias de seguridad",
                "state_attributes": reason,
            },
            "watch_device_health": {
                "name": "Salud de dispositivos",
                "state_attributes": reason,
            },
            "watch_system_health": {
                "name": "Salud del sistema",
                "state_attributes": reason,
            },
            "watch_zigbee": {
                "name": "Coordinador Zigbee",
                "state_attributes": reason,
            },
        },
        "sensor": {
            "open_incidents": {
                "name": "Incidentes abiertos",
                "unit_of_measurement": "incidentes",
            },
            "monitors_down": {
                "name": "Monitores caídos",
                "unit_of_measurement": "monitores",
            },
            "monitors_degraded": {
                "name": "Monitores degradados",
                "unit_of_measurement": "monitores",
            },
            "monitors_total": {"name": "Monitores"},
            "health_score": {"name": "Puntuación de salud"},
            "monitor_status": {"name": "Estado en WatchFor", "state": status_states},
            "response_time": {"name": "Tiempo de respuesta"},
            "uptime_30d": {"name": "Disponibilidad (30 días)"},
            "last_check": {"name": "Última comprobación"},
            "ssl_days_left": {"name": "Días restantes del certificado"},
            "ssl_expires": {"name": "Caducidad del certificado"},
            "domain_days_left": {"name": "Días restantes del dominio"},
            "domain_expires": {"name": "Caducidad del dominio"},
            "cpu": {"name": "CPU"},
            "memory": {"name": "Memoria"},
            "disk": {"name": "Disco"},
            "last_seen": {"name": "Visto por última vez"},
        },
        "switch": {"monitoring": {"name": "Monitorización"}},
        "button": {"check_now": {"name": "Comprobar ahora"}},
        "event": {
            "incident": {
                "name": "Incidente",
                "state_attributes": {"event_type": {"state": event_states}},
            },
            "organization_incident": {
                "name": "Incidente",
                "state_attributes": {"event_type": {"state": event_states}},
            },
        },
        "image": {"screenshot": {"name": "Última captura de pantalla"}},
        "calendar": {"maintenance": {"name": "Mantenimiento"}},
    },
    "device_automation": {
        "trigger_type": {
            "went_down": "Se ha caído",
            "recovered": "Se ha recuperado (de nuevo operativo)",
            "certificate_expires": "El certificado caduca dentro de los días indicados",
            "domain_expires": "El dominio caduca dentro de los días indicados",
            "incident_opened": "Incidente abierto",
            "incident_acknowledged": "Incidente reconocido",
            "incident_resolved": "Incidente resuelto",
            "went_offline": "El servidor se ha desconectado",
            "came_online": "El servidor ha vuelto a estar en línea",
            "disk_above": "El uso de disco ha superado el porcentaje indicado",
            "watch_problem": "{entity_name} informa de un problema",
            "watch_ok": "{entity_name} vuelve a estar OK",
        },
        "condition_type": {
            "is_down": "Está caído",
            "is_up": "Está operativo",
            "certificate_within": "El certificado caduca dentro de los días indicados",
            "domain_within": "El dominio caduca dentro de los días indicados",
            "has_open_incident": "Tiene un incidente abierto",
            "is_offline": "El servidor está sin conexión",
            "is_online": "El servidor está en línea",
            "disk_above": "El uso de disco supera el porcentaje indicado",
            "watch_is_problem": "{entity_name} informa de un problema",
            "watch_is_ok": "{entity_name} está OK",
        },
        "action_type": {
            "check_now": "Comprobar ahora",
            "pause": "Pausar la monitorización",
            "resume": "Reanudar la monitorización",
            "acknowledge": "Reconocer el incidente abierto",
            "start_maintenance": "Iniciar mantenimiento",
        },
        "extra_fields": {
            "days": "Días",
            "percent": "Porcentaje",
            "duration": "Duración",
            "for": "Durante al menos",
        },
        "extra_fields_descriptions": {
            "days": "Se cumple cuando quedan estos días o menos (14 = dos semanas o menos).",
            "percent": "Se cumple cuando el uso de disco del servidor supera este valor.",
            "duration": "Cuánto dura la ventana de mantenimiento, en minutos. Durante ese tiempo, los avisos quedan retenidos.",
            "for": "Se dispara solo cuando el estado se ha mantenido al menos este tiempo.",
        },
    },
    "exceptions": {
        "automation_device_missing": {
            "message": "El dispositivo de WatchFor {device_id} ya no existe o aún no se ha cargado."
        },
        "automation_entity_missing": {
            "message": "El dispositivo de WatchFor {device_id} no tiene habilitada la entidad {key}; habilítala en las entidades del dispositivo."
        },
        "admin_required": {
            "message": "Solo un administrador de Home Assistant puede cambiar los monitores de WatchFor."
        },
        "auth_failed": {
            "message": "WatchFor ha rechazado la clave o la sesión ha caducado."
        },
        "organization_gone": {
            "message": "Tu cuenta de WatchFor ya no tiene acceso a esta organización."
        },
        "rate_limited": {
            "message": "WatchFor ha pedido a Home Assistant que reduzca el ritmo; se volverá a intentar más tarde."
        },
        "update_failed": {
            "message": "No se han podido leer los datos de WatchFor: {error}"
        },
        "cannot_connect": {"message": "No se puede conectar con WatchFor: {error}"},
        "action_failed": {"message": "WatchFor no ha podido hacerlo: {error}"},
        "forbidden": {
            "message": "WatchFor no lo permite (la clave necesita acceso de escritura o se ha alcanzado un límite del plan): {error}"
        },
        "conflict": {"message": "No es posible ahora mismo: {error}"},
        "entry_not_found": {
            "message": "Esa organización de WatchFor no está configurada en Home Assistant."
        },
        "entry_not_loaded": {"message": "WatchFor no está conectado ahora mismo."},
        "entry_ambiguous": {
            "message": "Hay más de una organización de WatchFor conectada; elige una."
        },
        "not_a_monitor": {
            "message": "El dispositivo {device_id} no es un monitor de WatchFor."
        },
        "monitor_required": {
            "message": "Elige un monitor (dispositivo) o indica un ID de monitor."
        },
        "incident_required": {
            "message": "Indica un ID de incidente o elige el monitor cuyo incidente quieres gestionar."
        },
        "no_open_incident": {
            "message": "Ese monitor no tiene ningún incidente abierto."
        },
    },
    "issues": {
        "too_many_monitors": {
            "title": "Se muestran {limit} de {total} monitores de WatchFor",
            "description": "{organization} tiene {total} monitores; Home Assistant muestra los {limit} primeros para no sobrecargarse. Elige menos en WatchFor → Configurar → Monitores que se muestran en Home Assistant (por ejemplo, solo los monitores con la etiqueta home-assistant).",
        },
        "plan_limit": {
            "title": "El plan de WatchFor está al límite",
            "description": "WatchFor no ha podido crear un monitor para {organization}: {error}\n\nQuita una vigilancia en Configurar o mejora el plan de WatchFor; Home Assistant lo vuelve a intentar en el próximo reinicio o recarga.",
        },
        "watch_entities_missing": {
            "title": "«{watch}» vigila entidades que ya no existen",
            "description": "La vigilancia «{watch}» incluye {count} entidades que Home Assistant ya no tiene: {entities}. Se eliminaron o se renombraron, así que nada las comprueba. La vigilancia sigue juzgando las entidades que quedan; si no queda ninguna, comunica un problema a WatchFor.\n\nAbre *Ajustes › Dispositivos y servicios › WatchFor › Configurar › Editar o quitar vigilancias* y vuelve a elegir las entidades.",
        },
        "heartbeat_failed": {
            "title": "No se ha podido crear el monitor de WatchFor",
            "description": "No se ha podido crear un monitor para {organization}: {error}\n\nRecarga la integración para volver a intentarlo.",
        },
        "heartbeat_missing": {
            "title": "Se ha eliminado el monitor de WatchFor de «{watch}»",
            "fix_flow": {
                "step": {
                    "confirm": {
                        "title": "¿Volver a crearlo?",
                        "description": "El monitor de WatchFor de «{watch}» ya no existe, así que esta vigilancia no puede avisar. ¿Crear uno nuevo?",
                    }
                },
                "abort": {
                    "failed": "No se ha podido crear: {error}",
                    "reports_through_home": "No hay nada que hacer: «{watch}» ahora informa a través de la casa en WatchFor, así que el monitor anterior ya no hace falta.",
                },
            },
        },
        "entry_down": {
            "title": "{name} no se inicia: {devices} sin conexión",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} no se inicia",
                        "description": "{name} no se inicia {since}, así que {counted}. Si has quitado este dispositivo, elimina su entrada en **Ajustes › Dispositivos y servicios** ([abrir {integration}]({entry_url})) y la alerta se cerrará. Si debería funcionar, comprueba que tiene corriente y conexión.\n\nO deja de vigilarlo aquí: solo se omiten sus dispositivos (se deshace en Configurar › Configuración avanzada › Ignorar estos dispositivos).",
                        "menu_options": {
                            "stop_watching": "Dejar de vigilar {name}",
                        },
                    }
                },
                "abort": {"failed": "No se ha podido cambiar: {error}"},
            },
        },
        "matter_down": {
            "title": "{name} sin conexión: {devices} sin conexión",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} sin conexión",
                        "description": "{name} no llega a Matter Server {since}, así que {counted}. Comprueba que la app Matter Server (Ajustes › Aplicaciones) o tu propio servidor Matter esté en marcha. En cuanto lo esté, Home Assistant se reconecta solo en 10 minutos como mucho; recarga {name} en **Ajustes › Dispositivos y servicios** ([abrir]({entry_url})) para reconectar al momento.\n\nO deja de vigilar sus dispositivos aquí (se deshace en Configurar).",
                        "menu_options": {
                            "stop_watching": "Dejar de vigilar los dispositivos de {name}",
                        },
                    }
                },
                "abort": {"failed": "No se ha podido cambiar: {error}"},
            },
        },
        "zwave_down": {
            "title": "{name} sin conexión: {devices} sin conexión",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} sin conexión",
                        "description": "{name} no llega a Z-Wave JS {since}, así que {counted}. Comprueba que la app Z-Wave JS (Ajustes › Aplicaciones) o tu propio servidor Z-Wave JS esté en marcha y que el stick Z-Wave esté conectado. En cuanto lo esté, Home Assistant se reconecta solo en 10 minutos como mucho; recarga {name} en **Ajustes › Dispositivos y servicios** ([abrir]({entry_url})) para reconectar al momento.\n\nO deja de vigilar sus dispositivos aquí (se deshace en Configurar).",
                        "menu_options": {
                            "stop_watching": "Dejar de vigilar los dispositivos de {name}",
                        },
                    }
                },
                "abort": {"failed": "No se ha podido cambiar: {error}"},
            },
        },
        "integration_down": {
            "title": "{name} no está funcionando: {devices} sin conexión",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} no está funcionando",
                        "description": "{name} no se inicia {since}, así que {counted}. {moved} (por ejemplo, Zigbee2MQTT), desactiva o elimina {name} en **Ajustes › Dispositivos y servicios** ([abrir]({entry_url})) y la alerta se cerrará. Si {name} debería estar funcionando, revisa sus registros.\n\nO deja de vigilar sus dispositivos aquí (se deshace en Configurar).",
                        "menu_options": {
                            "stop_watching": "Dejar de vigilar los dispositivos de {name}",
                        },
                    }
                },
                "abort": {"failed": "No se ha podido cambiar: {error}"},
            },
        },
        "abandoned_integration": {
            "title": "Si ya no usas {name}, deja de vigilarla",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "Si ya no usas {name}…",
                        "description": "{count} dispositivos de {name} llevan sin conexión más de 6 horas{since}. Si ya no usas {name} (por ejemplo, tras pasar de ZHA a Zigbee2MQTT), WatchFor puede dejar de vigilarla. Si se trata de una caída pasajera, sigue vigilándola.\n\nEliminar o deshabilitar {name} en Home Assistant ([abrirla](/config/integrations/integration/{domain})) también lo resuelve. WatchFor nunca elimina ni deshabilita otra integración.",
                        "menu_options": {
                            "stop_watching": "Dejar de vigilar {name} (dispositivos y baterías)",
                            "keep_watching": "Seguir vigilando {name} (no volver a preguntar)",
                        },
                    }
                },
                "abort": {"failed": "No se ha podido cambiar: {error}"},
            },
        },
    },
    "services": {
        "acknowledge_incident": {
            "name": "Reconocer incidente",
            "description": "Reconoce un incidente abierto de WatchFor para que se detenga la escalada.",
            "fields": {
                "incident_id": incident_field,
                "device_id": device_field,
                **entry_fields,
            },
        },
        "resolve_incident": {
            "name": "Resolver incidente",
            "description": "Resuelve un incidente de WatchFor.",
            "fields": {
                "incident_id": incident_field,
                "device_id": device_field,
                **entry_fields,
            },
        },
        "pause_monitor": {
            "name": "Pausar monitor",
            "description": "Pausa un monitor de WatchFor (cierra sus incidentes abiertos).",
            "fields": {
                "device_id": device_field,
                "monitor_id": monitor_id_field,
                **entry_fields,
            },
        },
        "resume_monitor": {
            "name": "Reanudar monitor",
            "description": "Reanuda un monitor de WatchFor en pausa y ejecuta una comprobación.",
            "fields": {
                "device_id": device_field,
                "monitor_id": monitor_id_field,
                **entry_fields,
            },
        },
        "check_now": {
            "name": "Comprobar ahora",
            "description": "Ejecuta una comprobación inmediata de un monitor de WatchFor.",
            "fields": {
                "device_id": device_field,
                "monitor_id": monitor_id_field,
                **entry_fields,
            },
        },
        "start_maintenance": {
            "name": "Iniciar mantenimiento",
            "description": "Silencia los avisos de WatchFor durante un tiempo, p. ej., mientras trabajas en la red.",
            "fields": {
                "duration": {
                    "name": "Duración",
                    "description": "Minutos (de 5 a 43200).",
                },
                "name": {"name": "Nombre", "description": "Se muestra en WatchFor."},
                "device_id": {
                    "name": "Monitores",
                    "description": "Déjalo vacío para incluir todos los monitores que se muestran en Home Assistant.",
                },
                **entry_fields,
            },
        },
        "complete_maintenance": {
            "name": "Finalizar mantenimiento",
            "description": "Finaliza ahora el mantenimiento iniciado desde Home Assistant.",
            "fields": {
                "window_id": {
                    "name": "ID de la ventana de mantenimiento",
                    "description": "Déjalo vacío para finalizar todos los mantenimientos iniciados desde este Home Assistant.",
                },
                **entry_fields,
            },
        },
    },
}

# ---------------------------------------------------------------- 0.5.0
# Sensors gone from Home Assistant; the Zigbee2MQTT Availability tip.
sensor_steps = {
    "sensor": {
        "title": "«{name}» ya no está en Home Assistant",
        "description": "«{watch}» vigilaba **{name}** (`{entity_id}`). Se eliminó, se renombró o se volvió a emparejar, así que WatchFor dejó de comprobarlo.\n\n¿Qué debe hacer la vigilancia?",
        "menu_options": {
            "use_suggestion": "Usar {suggestion} en su lugar",
            "replace": "Sustituirlo por otro sensor…",
            "remove": "Quitarlo de esta vigilancia",
            "wait": "Esperar a un sensor",
        },
        "menu_option_descriptions": {
            "use_suggestion": "{suggestion_id} parece el mismo sensor, vuelto a emparejar o añadido hace poco.",
            "replace": "Elige el sensor que ocupa su lugar.",
            "remove": "La vigilancia sigue comprobando sus otros sensores. Si no queda ninguno, espera a uno nuevo.",
            "wait": "La vigilancia se queda en silencio hasta que se elija un sensor nuevo o vuelva el mismo. Su monitor de WatchFor se pausa y se conserva el historial.",
        },
    },
    "replace": {
        "title": "Sustituir «{name}»",
        "description": "Elige el sensor que «{watch}» vigilará en lugar de {name}. Se ofrecen sensores del mismo tipo; la mejor coincidencia ya está seleccionada.",
        "data": {"replacement": "Sensor nuevo"},
    },
}
sensor_aborts = {
    "nothing_gone": "No hay nada que arreglar: los sensores han vuelto o la vigilancia ha cambiado.",
    "failed": "No se ha podido cambiar la vigilancia: {error}",
}
z2m_flow = {
    "step": {
        "init": {
            "title": "¿Activar la disponibilidad en Zigbee2MQTT?",
            "description": "Zigbee2MQTT no avisa cuando un sensor de batería deja de dar señales, así que un sensor de fugas agotado seguiría pareciendo correcto. {count} de tus sensores dependen de esto.\n\n¿Activar la disponibilidad?",
            "menu_options": {
                "turn_on": "Activar",
                "in_z2m": "Lo haré en Zigbee2MQTT",
                "not_now": "Ahora no",
            },
        },
        "turn_on": {
            "title": "Activar la disponibilidad",
            "description": "WatchFor pide a Zigbee2MQTT que active la disponibilidad. Así, un dispositivo que deja de informar aparece como no disponible y tus vigilancias lo notan.\n\n- Los dispositivos de batería que se comunican pocas veces pueden aparecer sin conexión tras unas {hours} horas. Puedes cambiar ese tiempo en Zigbee2MQTT (Ajustes › Disponibilidad).\n- Zigbee2MQTT tiene que reiniciarse para que esto surta efecto.",
        },
        "restart": {
            "title": "¿Reiniciar Zigbee2MQTT?",
            "description": "Zigbee2MQTT tiene que reiniciarse para que la disponibilidad surta efecto (unos 30 s sin Zigbee). WatchFor lo trata como algo planificado: sin avisos ni anuncios por altavoz.",
            "menu_options": {"restart_now": "Reiniciar ahora", "later": "Más tarde"},
        },
    },
    "abort": {
        "z2m_unknown": "Ahora mismo Zigbee2MQTT no es accesible desde Home Assistant. Vuelve a intentarlo cuando esté funcionando.",
        "z2m_failed": "Zigbee2MQTT no lo ha aceptado: {error}",
        "z2m_restart_later": "La disponibilidad está activada y surtirá efecto cuando Zigbee2MQTT se reinicie.",
        "z2m_in_z2m": "Abre Zigbee2MQTT ([{url}]({url})) › Ajustes › Disponibilidad y actívala. Este mensaje desaparece en cuanto esté activada.",
        "z2m_in_z2m_no_link": "Abre Zigbee2MQTT › Ajustes › Disponibilidad y actívala. Este mensaje desaparece en cuanto esté activada.",
        "z2m_not_now": "De acuerdo, ahora no. WatchFor no volverá a sacar el tema.",
    },
}

S["options"]["step"]["init"]["menu_options"]["gone"] = "Cuando desaparecen sensores"
S["options"]["step"]["init"]["menu_option_descriptions"]["gone"] = (
    "Qué hace una vigilancia cuando un sensor se elimina, se renombra o se vuelve a emparejar."
)
S["options"]["step"]["gone"] = {
    "title": "Cuando desaparecen sensores",
    "description": "Un sensor puede salir de Home Assistant: un dispositivo eliminado, una integración sustituida (ZHA → Zigbee2MQTT), una entidad renombrada. A un sensor renombrado se le sigue automáticamente; para los demás casos, eliges aquí.\n\nUn incidente funciona como una tarea pendiente: sigue abierto hasta que sustituyas el sensor, lo quites de la vigilancia o dejes que la vigilancia espere a un sensor. Resolverlo en WatchFor equivale a «Esperar a un sensor»: la vigilancia espera entonces en silencio, con su monitor de WatchFor en pausa. Con «Solo notificación de Home Assistant», la vigilancia espera a un sensor de inmediato y Reparaciones te pregunta qué hacer.",
    "data": {
        "gone_all": "Han desaparecido todos los sensores de una vigilancia",
        "gone_some": "Han desaparecido algunos sensores de una vigilancia",
        "gone_new_sensor": "Una vigilancia en espera vuelve a encontrar el mismo sensor",
    },
    "data_description": {
        "gone_all": "La vigilancia no protege nada hasta que actúes. Un incidente de advertencia se ve en WatchFor y no cuenta para la disponibilidad; un sensor eliminado nunca se anuncia por un altavoz.",
        "gone_some": "La vigilancia sigue comprobando los demás.",
        "gone_new_sensor": "El mismo dispositivo vuelto a emparejar (misma dirección Zigbee o de red).",
    },
}
S["options"]["step"]["watch_details"]["data"]["gone_action"] = (
    "Si desaparecen todos los sensores de esta vigilancia"
)
S["options"]["step"]["watch_details"]["data_description"]["gone_action"] = (
    "Por ejemplo, «Incidente crítico» para tu único detector de humo."
)
S["options"]["step"].update(sensor_steps)
S["options"]["abort"].update(sensor_aborts)
S["selector"]["watch_action"]["options"]["fix_sensors"] = "Arreglar sensores que faltan"
S["selector"]["gone_all"] = {
    "options": {
        "critical": "Incidente crítico",
        "warning": "Incidente de advertencia",
        "notify": "Solo notificación de Home Assistant",
    }
}
S["selector"]["gone_some"] = {
    "options": {
        "notice": "Una nota en la vigilancia y en Reparaciones",
        "warning": "Incidente de advertencia",
    }
}
S["selector"]["gone_new_sensor"] = {
    "options": {"ask": "Preguntarme", "auto": "Usarlo automáticamente"}
}
S["selector"]["gone_action"] = {
    "options": {
        "default": "Según «Cuando desaparecen sensores»",
        "critical": "Incidente crítico",
        "warning": "Incidente de advertencia",
        "notify": "Solo notificación de Home Assistant",
    }
}
S["issues"]["heartbeat_missing"]["fix_flow"]["step"]["init"] = {
    "title": "Se ha eliminado el monitor de WatchFor de «{watch}»",
    "description": "El monitor de WatchFor de «{watch}» ya no existe, así que esta vigilancia no puede avisar.",
    "menu_options": {
        "confirm": "Volver a crear el monitor",
        "remove_watch": "Quitar la vigilancia",
    },
}
S["issues"]["watch_sensors_gone"] = {
    "title": "{watch}: «{entities}» ya no está en Home Assistant",
    "fix_flow": {"step": dict(sensor_steps), "abort": dict(sensor_aborts)},
}
S["issues"]["watch_sensors_gone_many"] = {
    "title": "{watch}: {count} sensores ya no están en Home Assistant",
    "fix_flow": {"step": dict(sensor_steps), "abort": dict(sensor_aborts)},
}
S["issues"]["watch_waiting"] = {
    "title": "{watch} espera a un sensor",
    "fix_flow": {
        "step": {
            "init": {
                "title": "{watch} espera a un sensor",
                "description": "Todos los sensores de «{watch}» han salido de Home Assistant, así que la vigilancia espera a un sensor: no se comprueba nada, su monitor de WatchFor está en pausa y el historial se conserva.",
                "menu_options": {
                    "pick": "Elegir un sensor…",
                    "keep_waiting": "Seguir esperando (sin más recordatorios)",
                    "remove_delete": S["selector"]["watch_action"]["options"][
                        "remove_delete"
                    ],
                    "remove_pause": S["selector"]["watch_action"]["options"][
                        "remove_pause"
                    ],
                },
                "menu_option_descriptions": {
                    "pick": "La vigilancia lo comprueba a partir de ahora; su monitor de WatchFor se reanuda.",
                    "keep_waiting": "Para cuando vayas a emparejar un sensor nuevo más adelante.",
                },
            },
            "pick": {
                "title": "Elegir un sensor para {watch}",
                "description": "Se ofrecen sensores del mismo tipo.",
                "data": {"replacement": "Sensor"},
            },
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["sensors_moved"] = {
    "title": "Han desaparecido {count} sensores de {from}. ¿Los has movido a {to}?",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Han desaparecido {count} sensores de {from}",
                "description": "Parece que los has movido a {to}. WatchFor ha encontrado el mismo dispositivo para {matched} de ellos:\n\n{rows}\n\nUsa estas coincidencias, revísalos uno a uno o deja que las vigilancias esperen a sus sensores.",
                "menu_options": {
                    "use_matches": "Usar las coincidencias (los demás esperan)",
                    "one_by_one": "Uno a uno…",
                    "wait_all": "Esperar a los sensores",
                },
            },
            **sensor_steps,
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["new_sensor"] = {
    "title": "«{watch}» puede usar {new} en lugar de {old}",
    "fix_flow": {
        "step": {
            "init": {
                "title": "¿Usar el sensor nuevo?",
                "description": "`{entity_id}` parece el mismo dispositivo que espera la vigilancia. ¿Usarlo? La vigilancia empieza a comprobarlo y su monitor de WatchFor se reanuda.",
            }
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["sensor_back"] = {
    "title": "«{watch}»: {old} ha vuelto a Home Assistant",
    "fix_flow": {
        "step": {
            "init": {
                "title": "¿Volver a comprobar {old}?",
                "description": "`{entity_id}` es justo el sensor que espera la vigilancia, de vuelta en Home Assistant. ¿Volver a comprobarlo? La vigilancia empieza a comprobarlo y su monitor de WatchFor se reanuda.",
            }
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["z2m_availability"] = {
    "title": "Zigbee2MQTT no avisa cuando un sensor de batería deja de dar señales",
    "fix_flow": z2m_flow,
}
S["issues"]["z2m_restart"] = {
    "title": "Zigbee2MQTT tiene que reiniciarse para que la disponibilidad surta efecto",
    "fix_flow": z2m_flow,
}


# ---- 0.6.0: one home, one channel (onboarding, battery levels, homes) ----
S["config"]["step"]["watched"] = {
    "title": "Casi listo",
    "description": "{headline} Lo que se vigila:\n{watched}\n\n{recipient}\n\n{result}\n\nTodo lo de abajo es opcional; puedes cambiarlo más adelante en WatchFor.",
    "menu_options": {
        "test_alert": "Envíame una alerta de prueba",
        "telegram": "Recibir alertas en Telegram",
        "app": "Recibir alertas en la app de WatchFor",
        "email": "Recibir alertas por correo",
        "finish": "Terminar la configuración",
    },
    "menu_option_descriptions": {
        "test_alert": "Sale ahora mismo, igual que una alerta real.",
        "telegram": "Abre el bot de WatchFor: pulsa Iniciar y vuelve.",
        "app": "Alertas push en tu teléfono.",
        "email": "A la dirección de correo de tu cuenta de WatchFor.",
        "finish": "La casa aparece en WatchFor en unos segundos.",
    },
}
S["config"]["step"]["app"] = {
    "title": "App de WatchFor",
    "description": "1. Instala la app: [Google Play]({play_url}){qr}\n\nInicia sesión con tu cuenta de WatchFor y las alertas de esta casa llegarán como notificaciones push. Pulsa **Enviar** para volver.",
}
S["config"]["progress"]["telegram"] = (
    "Abre [el bot de WatchFor en Telegram]({link}) en el teléfono o el ordenador y pulsa **Iniciar**. Esta ventana avanza sola en cuanto Telegram queda conectado (hasta 5 minutos)."
)
S["config"]["create_entry"]["created_home_more"] = (
    "WatchFor ahora vigila **{home}** como una sola casa: una conexión y un informe para todas las vigilancias. [Abrir la casa en WatchFor]({home_url}).\n\nTambién se creó:\n{created}\n\nLas alertas las envía el propio WatchFor, así que llegan aunque en casa se corte la luz o internet. [Qué sale de tu casa]({privacy_url}).\n\nSi Home Assistant te pide ahora nombrar dispositivos y elegir áreas, puedes pulsar **Omitir y terminar**."
)
S["config"]["create_entry"]["created_home"] = (
    "WatchFor ahora vigila **{home}** como una sola casa: una conexión y un informe para todas las vigilancias. [Abrir la casa en WatchFor]({home_url}).\n\nLas alertas las envía el propio WatchFor, así que llegan aunque en casa se corte la luz o internet. [Qué sale de tu casa]({privacy_url}).\n\nSi Home Assistant te pide ahora nombrar dispositivos y elegir áreas, puedes pulsar **Omitir y terminar**."
)
S["config"]["step"]["telegram"] = {"title": "Conectar Telegram"}
S["options"]["step"]["advanced"]["data"]["battery_critical"] = (
    "Límite de batería crítica"
)
S["options"]["step"]["advanced"]["data"]["battery_critical_safety"] = (
    "Límite crítico de los sensores de seguridad"
)
S["options"]["step"]["advanced"]["data_description"]["battery_threshold"] = (
    "Una batería en este nivel o por debajo cuenta como baja."
)
S["options"]["step"]["advanced"]["data_description"]["battery_critical"] = (
    "Una batería en este nivel o por debajo es crítica: WatchFor te avisa al momento. No puede ser mayor que el límite de batería baja."
)
S["options"]["step"]["advanced"]["data_description"]["battery_critical_safety"] = (
    "Lo mismo para las baterías de los sensores de fuga, humo, gas y puerta que cubre una vigilancia de seguridad: avisan antes."
)
S["options"]["error"]["critical_above_low"] = (
    "Un límite crítico no puede ser mayor que el límite de batería baja."
)
S["options"]["error"]["safety_below_critical"] = (
    "El límite de los sensores de seguridad no puede ser menor que el límite crítico."
)
S["options"]["step"]["advanced"]["description"] = "{home_note}"
S["options"]["step"]["gone"]["description"] += "\n\n{home_note}"
S["options"]["step"]["gone"]["data"]["new_safety_sensor"] = (
    "Se empareja un sensor nuevo de fuga, humo o puerta"
)
S["options"]["step"]["gone"]["data_description"]["new_safety_sensor"] = (
    "Añadirlo por sí solo a la vigilancia de seguridad de su tipo, o preguntar antes en Reparaciones."
)
S["selector"]["new_safety_sensor"] = {
    "options": {"auto": "Añadirlo automáticamente", "ask": "Preguntarme antes"}
}
S["config"]["step"]["privacy"] = {
    "title": "¿Nombres de los sensores en WatchFor?",
    "description": "WatchFor tiene que saber cuándo algo va mal. No necesita saber cómo se llaman tus sensores. Elige qué contienen los informes a WatchFor ([qué sale de tu casa]({privacy_url})).\n\nEn modo privado una alerta dice «Fuga de agua · 1 sensor reports a problem», y abres Home Assistant para ver cuál. Puedes cambiarlo más adelante en Configurar › Ajustes avanzados.",
    "menu_options": {
        "share_names": "Compartir los nombres de los sensores (alertas más útiles)",
        "private_names": "Privado: los nombres se quedan en Home Assistant",
    },
    "menu_option_descriptions": {
        "share_names": "Las alertas dicen el sensor, la habitación y el nivel de batería: «Fuga cocina: mojado».",
        "private_names": "Solo salen de tu casa los problemas y las cifras. Tus propias vigilancias se llaman «Watch 1», «Watch 2»…",
    },
}
S["options"]["step"]["advanced"]["data"]["private_mode"] = (
    "Modo privado: los nombres se quedan en Home Assistant"
)
S["options"]["step"]["advanced"]["data_description"]["private_mode"] = (
    "Los informes solo envían problemas y cifras: ningún nombre de sensor, dispositivo o habitación, ningún ID de entidad, ningún porcentaje de batería, y tus propias vigilancias se llaman «Watch 1», «Watch 2»… Una alerta dice entonces «Fuga de agua · 1 sensor reports a problem», y abres Home Assistant para ver cuál."
)
S["issues"]["home_waiting_for_slot"] = {
    "title": "Tu casa de WatchFor espera una plaza libre",
    "description": "El plan de WatchFor de {organization} no tiene ninguna plaza libre para casas, así que WatchFor aún no vigila esta casa como una sola casa. Las vigilancias que ya tenían su propio monitor de WatchFor lo conservan hasta entonces. Libera una plaza o cambia de plan; Home Assistant cambia solo.",
}
S["issues"]["home_claim_blocked"] = {
    "title": "WatchFor aún no pudo agrupar las vigilancias de esta casa",
    "description": "{reason}\n\nWatchFor no cambió nada: cada vigilancia conserva su propio monitor de WatchFor y avisa como antes. Revisa tus casas en WatchFor ({url}); Home Assistant lo vuelve a intentar cada pocas horas.",
}
S["issues"]["home_unmerged"] = {
    "title": "Esta casa ya no es una sola casa en WatchFor",
    "fix_flow": {
        "step": {
            "init": {
                "title": "¿Volver a agrupar las vigilancias en una sola casa?",
                "description": "La casa de {organization} ya no está en WatchFor: se volvió a dividir en monitores por vigilancia o se eliminó. Si se dividió, cada vigilancia vuelve a informar a su propio monitor de WatchFor. Si se eliminó, nada vigila esta casa desde fuera hasta que vuelvas a agrupar las vigilancias. Envía para que vuelvan a ser una casa, o ignóralo para dejarlo todo como está.",
            }
        },
        "abort": {"failed": "No se pudo: {error}"},
    },
}
S["config"]["step"]["package"]["description"] = "\n".join(
    "{plan_line}" if "{free_slots}" in _line else _line
    for _line in S["config"]["step"]["package"]["description"].split("\n")
)
S["config"]["step"]["package"]["data_description"]["device_health"] = (
    "Avisa cuando se desconectan dispositivos (no disponibles durante 15 min) o una batería está al 20 % o menos."
)
S["config"]["step"]["package"]["data_description"]["suggestions"] = (
    "Vigilancias ya preparadas para los sensores que hemos encontrado."
)
S["config"]["create_entry"]["created_waiting"] = (
    "Todas las casas de tu plan están en uso, así que por ahora cada vigilancia tiene su propio monitor de WatchFor, como antes:\n{created}\n\nEn cuanto quede una casa libre (elimina una en WatchFor › Casas o pasa a un plan mayor), se convierten solas en una casa. Hasta entonces lo recuerda una nota en Ajustes › Reparaciones. [Qué sale de tu casa]({privacy_url}).\n\nSi Home Assistant te pide ahora nombrar dispositivos y elegir áreas, puedes pulsar **Omitir y terminar**."
)
S["config"]["create_entry"]["created_home_paused"] = (
    "**{home}** está en WatchFor, pero la casa está **en pausa** allí: no sale ninguna alerta hasta que la reanudes ([abrir la casa]({home_url})). Hasta entonces te lo recuerda Ajustes › Reparaciones.\n\n[Qué sale de tu casa]({privacy_url}).\n\nSi Home Assistant te pide ahora nombrar dispositivos y elegir áreas, puedes pulsar **Omitir y terminar**."
)
S["config"]["error"]["homes_busy"] = (
    "WatchFor está ocupado ahora mismo (demasiadas solicitudes). Espera un momento y pulsa Enviar de nuevo: no se configuró nada dos veces."
)
S["issues"]["home_paused"] = {
    "title": "Tu casa de WatchFor está en pausa",
    "description": "La casa de {organization} está en pausa en WatchFor, así que no sale ninguna alerta por ella, ni siquiera si Home Assistant se desconecta. Home Assistant sigue enviando informes. Reanúdala en WatchFor ([abrir la casa]({url})); su historial y sus ajustes se conservan.",
}
S["issues"]["home_too_many_checks"] = {
    "title": "Más de 64 comprobaciones para una casa",
    "description": "Una casa de WatchFor informa como mucho de {limit} comprobaciones, y esta tiene {count}. Las primeras {limit} van en el informe de la casa; las otras {left} conservan su propio monitor de WatchFor si lo tenían y, si no, no se vigilan desde fuera. Quita algunas vigilancias en Configurar para que todo quepa en la casa.",
}
S["issues"]["new_safety_sensor"] = {
    "title": "Sensor nuevo {sensor}: ¿vigilarlo en «{watch}»?",
    "fix_flow": {
        "step": {
            "init": {
                "title": "¿Vigilar {sensor}?",
                "description": "`{entity_id}` se acaba de emparejar y se parece a los sensores de la vigilancia de seguridad «{watch}». Envía para añadirlo, o ignora esto para dejarlo fuera.",
            }
        },
        "abort": {
            "failed": "No se pudo: {error}",
            "nothing_new": "Ese sensor o esa vigilancia ya no existe.",
        },
    },
}

# 0.6.7: Repairs notes when WatchFor's answer or address can't be used.
S["issues"]["metrics_unavailable"] = {
    "title": "No se pueden leer las cifras de disponibilidad de WatchFor",
    "description": (
        "Home Assistant no ha podido leer de WatchFor las cifras de disponibilidad, tiempo de respuesta y caducidad de {organization}: {error}\n\nTodo lo demás sigue funcionando y esas cifras se quedan como se leyeron por última vez. Home Assistant lo vuelve a intentar cada 5 minutos; este aviso desaparece cuando funcione."
    ),
}
S["issues"]["ping_refused"] = {
    "title": "Home Assistant ha dejado de enviar señales de vida a WatchFor",
    "description": (
        "WatchFor ha dado a {organization} una dirección de señal de vida que no está en el servidor de WatchFor con el que se configuró esta integración ({server}), así que Home Assistant no ha enviado nada allí. Hasta que se arregle, WatchFor no recibe ninguna señal de vida ni informe de esta casa y puede avisar de que está desconectada.\n\nSi {server} es el servidor correcto, elimina la integración de WatchFor y vuelve a añadirla para que WatchFor dé una dirección nueva. Este aviso desaparece en cuanto salga una señal de vida."
    ),
}
S["issues"]["screenshot_refused"] = {
    "title": "No se ha cargado una captura de pantalla de WatchFor",
    "description": (
        "WatchFor ha dado a Home Assistant un enlace a una captura de pantalla de {monitor} que no está en el almacenamiento propio de WatchFor ({host}), así que Home Assistant no lo ha abierto y sigue mostrando la última captura. Este aviso desaparece cuando se cargue una captura."
    ),
}
# 0.7: the sensors of the machine Home Assistant runs on.
S["entity"]["sensor"].update(
    {
        "host_cpu": {"name": "CPU"},
        "host_memory": {"name": "Memoria"},
        "host_disk": {"name": "Disco"},
        "host_disk_free": {"name": "Espacio libre en disco"},
        "host_database": {"name": "Tamaño de la base de datos"},
    }
)

# 0.7.0: one mode. Home Assistant connects to WatchFor only as a home: no
# monitor per watch, no claim, nothing deleted or re-created per watch.
S["config"]["step"]["api_key"]["description"] = (
    "Crea una clave en WatchFor: [Settings → API keys]({keys_url}). {scopes}\n\n¿No tienes cuenta de WatchFor? [Crea una gratis]({signup_url})."
)
S["config"]["step"]["access"] = {
    "title": "¿Qué puede cambiar Home Assistant en WatchFor?",
    "description": "Puedes cambiarlo más adelante en Configurar (vuelves a iniciar sesión).",
    "menu_options": {
        "access_write": "Lectura + escritura (recomendado)",
        "access_home_only": "Lectura + solo esta casa",
        "access_read": "Solo lectura",
    },
    "menu_option_descriptions": {
        "access_write": "Esta casa, tus monitores, incidentes y mantenimiento: reconoce y pausa desde Home Assistant.",
        "access_home_only": "Acceso mínimo: Home Assistant solo cambia esta casa. Reconoce incidentes y pausa monitores en WatchFor.",
        "access_read": "Tus monitores en Home Assistant, pero ninguna casa en WatchFor: nada vigila esta casa desde fuera.",
    },
}
S["config"]["error"].pop("plan_limit")
for _key in ("created", "created_partial", "created_waiting"):
    S["config"]["create_entry"].pop(_key)
S["config"]["create_entry"]["created_no_home"] = (
    "WatchFor Homes aún no está disponible para tu organización, así que WatchFor aún no vigila esta casa desde fuera. Tus vigilancias se comprueban en Home Assistant, y una nota en Ajustes › Reparaciones te avisa cuando esto cambie; Home Assistant pregunta a WatchFor una vez al día.\n\nTambién creado:\n{created}\n\n[Abrir WatchFor]({dashboard_url}). [Qué sale de tu casa]({privacy_url}).\n\nSi ahora Home Assistant te pide poner nombre a los dispositivos y elegir áreas, puedes pulsar directamente **Saltar y terminar**."
)
S["config"]["create_entry"]["created_read_only"] = (
    "Tus monitores de WatchFor ya están en Home Assistant. Con una conexión de solo lectura, WatchFor no vigila esta casa desde fuera.\n\n[Abrir WatchFor]({dashboard_url}). [Qué sale de tu casa]({privacy_url}).\n\nSi ahora Home Assistant te pide poner nombre a los dispositivos y elegir áreas, puedes pulsar directamente **Saltar y terminar**."
)
S["config"]["step"]["reauth_confirm"]["description"] = (
    "La sesión de WatchFor de {organization} ha caducado. Vuelve a iniciar sesión para que los monitores en Home Assistant sigan al día. (Mientras tanto, Home Assistant ha seguido informando a WatchFor.)"
)
S["options"]["step"]["watch_confirm"]["description"] = (
    "**{preview}**\n\nAhora mismo esta vigilancia cubre {count}. Al guardar se añade a las comprobaciones de esta casa en WatchFor."
)
S["options"]["step"]["watch_confirm_private"]["description"] = (
    "**{preview}**\n\nAhora mismo esta vigilancia cubre {count}. Al guardar se añade a las comprobaciones de esta casa en WatchFor.\n\n🔒 Esta vigilancia incluye una persona, un teléfono o un sensor de ubicación. WatchFor solo sabe que la regla se ha cumplido, nunca dónde está nadie."
)
S["options"]["step"]["presets"]["data"].pop("remove_mode")
S["options"]["step"]["presets"]["data_description"].pop("remove_mode")
for _key in ("silence_minutes",):
    S["options"]["step"]["advanced"]["data"].pop(_key)
    S["options"]["step"]["advanced"]["data_description"].pop(_key)
S["options"]["step"]["advanced"]["data_description"]["extra_tags"] = (
    "Se añaden a las comprobaciones desde fuera que crea este Home Assistant, p. ej., para agrupar varias casas."
)
S["options"]["step"]["advanced"]["data_description"]["remove_mode"] = (
    "Qué pasa con esta casa y las comprobaciones desde fuera en WatchFor."
)
S["options"]["step"]["gone"]["description"] = (
    "Un sensor puede salir de Home Assistant: un dispositivo eliminado, una integración sustituida (ZHA → Zigbee2MQTT), una entidad renombrada. A un sensor renombrado se le sigue automáticamente; para los demás casos, eliges aquí.\n\nEl informe de la casa indica qué sensores faltan hasta que sustituyas el sensor, lo quites de la vigilancia o dejes que la vigilancia espere a un sensor (su comprobación queda entonces en pausa en WatchFor y el historial se conserva). Con «Solo notificación de Home Assistant», la vigilancia espera a un sensor de inmediato y Reparaciones te pregunta qué hacer.\n\n{home_note}"
)
S["options"]["step"]["init"]["menu_options"]["access"] = "Acceso"
S["options"]["step"]["init"]["menu_option_descriptions"]["access"] = (
    "Qué puede cambiar Home Assistant en WatchFor: lectura + escritura, solo esta casa o solo lectura."
)
S["options"]["step"]["access"] = {
    "title": "Acceso",
    "description": "Ahora: **{current}**. Para cambiarlo, vuelve a iniciar sesión en WatchFor y elige allí el acceso. Envía para empezar.",
}
S["options"]["abort"]["reauth_started"] = (
    "Home Assistant te pide que vuelvas a iniciar sesión en WatchFor: abre la notificación en Ajustes."
)
S["options"]["error"].pop("plan_limit")
S["options"]["error"].pop("forbidden")
S["options"]["error"].pop("cannot_connect")
S["selector"]["watch_action"]["options"] = {
    "edit": "Editar",
    "fix_sensors": "Arreglar sensores que faltan",
    "remove": "Quitar",
}
S["selector"]["remove_mode"]["options"] = {
    "delete": "Eliminar la casa y las comprobaciones que creó",
    "pause": "Pausar la casa (conserva el historial)",
    "keep": "Dejarlos funcionando",
}
for _key in (
    "plan_limit",
    "heartbeat_failed",
    "heartbeat_missing",
    "home_claim_blocked",
):
    S["issues"].pop(_key)
_waiting = S["issues"]["watch_waiting"]["fix_flow"]["step"]["init"]
_waiting["description"] = (
    "Todos los sensores de «{watch}» han salido de Home Assistant, así que la vigilancia espera a un sensor: no se comprueba nada, su comprobación está en pausa en WatchFor y el historial se conserva."
)
_waiting["menu_options"] = {
    "pick": "Elegir un sensor…",
    "keep_waiting": "Seguir esperando (sin más recordatorios)",
    "remove": "Quitar la vigilancia",
}
_waiting["menu_option_descriptions"]["pick"] = (
    "La vigilancia lo comprueba a partir de ahora; su comprobación en WatchFor sigue."
)
S["issues"]["new_sensor"]["fix_flow"]["step"]["init"]["description"] = (
    "`{entity_id}` parece el mismo dispositivo que espera la vigilancia. ¿Usarlo? La vigilancia empieza a comprobarlo y su comprobación en WatchFor sigue."
)
S["issues"]["sensor_back"]["fix_flow"]["step"]["init"]["description"] = (
    "`{entity_id}` es justo el sensor que espera la vigilancia, de vuelta en Home Assistant. ¿Volver a comprobarlo? La vigilancia empieza a comprobarlo y su comprobación en WatchFor sigue."
)
S["issues"]["home_waiting_for_slot"] = {
    "title": "Tu casa de WatchFor espera una plaza libre",
    "description": "El plan de WatchFor de {organization} no tiene ninguna plaza libre para casas, así que WatchFor aún no vigila esta casa. Libera una plaza o cambia de plan; la casa empieza sola.",
}
S["issues"]["home_unmerged"] = {
    "title": "Esta casa se quitó de WatchFor",
    "fix_flow": {
        "step": {
            "init": {
                "title": "¿Volver a añadir esta casa a WatchFor?",
                "description": "La casa de {organization} se quitó de WatchFor, así que nada la vigila desde fuera. Envía para volver a añadirla, o ignora esto para dejarla fuera.",
            }
        },
        "abort": {"failed": "No se pudo: {error}"},
    },
}
S["issues"]["home_too_many_checks"] = {
    "title": "Vigilancias que no se envían a WatchFor: {count}",
    "description": "Una casa de WatchFor tiene como mucho {limit} comprobaciones. Estas vigilancias superan el límite y no se envían a WatchFor, así que nada las vigila desde fuera: {watches}.\n\nQuita o combina vigilancias en Configurar para enviarlas.",
}
S["issues"]["homes_unavailable"] = {
    "title": "WatchFor Homes aún no está disponible para tu organización",
    "description": "WatchFor Homes aún no está disponible para {organization}, así que WatchFor no vigila esta casa desde fuera. Tus vigilancias se siguen comprobando en Home Assistant y tus monitores siguen funcionando.\n\nQuédate en WatchFor para Home Assistant 0.6.x hasta entonces. Home Assistant vuelve a preguntar a WatchFor una vez al día; esta nota desaparece cuando la casa esté configurada.",
}

# 0.7.0: sensor groups are gone (they needed a monitor per watch). Sensor
# values no longer go to WatchFor; Home Assistant judges those watches and
# reports problems in the home's report.
S["options"]["step"]["init"]["menu_options"].pop("sensor_groups")
S["options"]["step"]["init"]["menu_option_descriptions"].pop("sensor_groups")
S["options"]["step"].pop("sensor_groups")
S["options"]["step"]["advanced"]["data"].pop("send_entity_ids")
S["options"]["step"]["advanced"]["data_description"].pop("send_entity_ids")

# 0.7.0: no homes for the organization (404) and a connection that can't add
# the home (403) are told apart.
S["issues"]["homes_unavailable"] = {
    "title": "WatchFor Homes aún no está disponible para tu organización",
    "description": "WatchFor Homes aún no está disponible para {organization}, así que WatchFor no te avisará de estas vigilancias. Quédate en 0.6.x hasta entonces: 0.7.0 detiene los monitores antiguos de cada vigilancia y empezarían a alertar.\n\nTus vigilancias se siguen comprobando en Home Assistant y tus monitores siguen funcionando. Home Assistant vuelve a preguntar a WatchFor una vez al día; esta nota desaparece cuando la casa quede configurada.",
}
S["config"]["create_entry"]["created_no_home"] = (
    "WatchFor Homes aún no está disponible para tu organización, así que WatchFor no te avisará de estas vigilancias. Quédate en 0.6.x hasta entonces: 0.7.0 detiene los monitores antiguos de cada vigilancia y empezarían a alertar. Una nota en Ajustes › Reparaciones te dirá cuándo cambia.\n\nTambién se creó:\n{created}\n\n[Abrir WatchFor]({dashboard_url}). [Qué sale de tu casa]({privacy_url}).\n\nSi Home Assistant te pide ahora nombrar dispositivos y elegir áreas, puedes pulsar **Omitir y terminar**."
)
S["issues"]["home_blocked"] = {
    "title": "Esta conexión de WatchFor no puede añadir esta casa",
    "fix_flow": {
        "step": {
            "init": {
                "title": "¿Volver a conectar con WatchFor?",
                "description": "WatchFor se negó a añadir la casa de {organization}: {reason}\n\nPasa con el inicio de sesión de un miembro que no es propietario ni administrador, una clave de solo lectura o una clave «solo esta casa» creada para otro Home Assistant. Confirma para volver a iniciar sesión (o pegar una clave nueva) como propietario o administrador. Home Assistant también vuelve a preguntar una vez al día.",
            }
        },
        "abort": {"failed": "No se pudo: {error}"},
    },
}
S["config"]["error"]["home_refused"] = (
    "WatchFor se negó a añadir esta casa: este inicio de sesión o esta clave no pueden añadir casas (un miembro que no es propietario ni administrador, una clave de solo lectura o una clave «solo esta casa» creada para otro Home Assistant). Inicia sesión como propietario o administrador, o usa una clave nueva."
)

# 0.7.0 QA: Homes availability told before the questions (a new install never
# hears about 0.6.x), a refusal at setup with WatchFor's reason and two ways
# on, a reconnect from Repairs that says why (never "expired").
S["config"]["step"]["homes_unavailable"] = {
    "title": "WatchFor Homes aún no está disponible",
    "description": "WatchFor Homes aún no está disponible para {organization}: tus vigilancias siguen funcionando en Home Assistant, pero WatchFor no puede avisarte de ellas.\n\nPuedes terminar la configuración ahora: Home Assistant pregunta a WatchFor una vez al día y añade esta casa cuando Homes esté disponible.",
}
S["config"]["step"]["home_refused"] = {
    "title": "WatchFor no puede añadir esta casa",
    "description": "WatchFor se negó a añadir esta casa: {reason}\n\nPasa con el inicio de sesión de un miembro que no es propietario ni administrador, una clave de solo lectura o una clave «solo esta casa» creada para otro Home Assistant.",
    "menu_options": {
        "refused_finish": "Terminar sin casa (Ajustes › Reparaciones ofrece volver a conectar)",
        "refused_back": "Volver y conectar como propietario o administrador",
    },
}
S["config"]["step"]["reauth_home"] = {
    "title": "Vuelve a conectar para que WatchFor pueda añadir esta casa",
    "description": "WatchFor se negó a añadir la casa de {organization}: {reason}\n\nInicia sesión de nuevo como propietario o administrador de la organización, o pega una clave de lectura + escritura. Mientras tanto, tus vigilancias siguen funcionando en Home Assistant.",
}
_tail = S["config"]["create_entry"]["created_no_home"].split("\n\n", 1)[1]
S["config"]["create_entry"]["created_no_home"] = (
    "WatchFor Homes aún no está disponible para tu organización: tus vigilancias siguen funcionando en Home Assistant, pero WatchFor no puede avisarte de ellas. Home Assistant pregunta a WatchFor una vez al día y añade esta casa cuando Homes esté disponible; mientras tanto lo indica una nota en Ajustes › Reparaciones."
    + "\n\n"
    + _tail
)
S["config"]["create_entry"]["created_home_blocked"] = (
    "Esta casa no está en WatchFor: WatchFor se negó a añadirla ({reason}). Tus vigilancias siguen funcionando en Home Assistant, pero WatchFor no puede avisarte de ellas. Ajustes › Reparaciones ofrece volver a conectar como propietario o administrador; Home Assistant también vuelve a preguntar una vez al día."
    + "\n\n"
    + _tail
)
S["config"]["error"].pop("home_refused")
S["issues"]["homes_unavailable_new"] = {
    "title": "WatchFor Homes aún no está disponible para tu organización",
    "description": "WatchFor Homes aún no está disponible para {organization}: tus vigilancias siguen funcionando en Home Assistant, pero WatchFor no puede avisarte de ellas.\n\nHome Assistant vuelve a preguntar a WatchFor una vez al día; esta nota desaparece cuando la casa quede configurada.",
}
S["issues"]["home_blocked"]["fix_flow"]["abort"]["reconnect_started"] = (
    "Vuelve a conectar para que WatchFor pueda añadir esta casa: abre [WatchFor en Ajustes › Dispositivos y servicios]({url}) y termina allí la conexión. Esta nota desaparece cuando se añada la casa."
)

# QA batch 2: Repairs' own Ignore (in the note's menu) is named, never a
# button this dialog doesn't have.
S["issues"]["home_unmerged"]["fix_flow"]["step"]["init"]["description"] = (
    "La casa de {organization} se quitó de WatchFor, así que nada la vigila desde fuera. Envía para añadirla de nuevo. Para dejarla fuera, cierra esto y elige **Ignorar** en el menú ⋮ de esta nota, en Ajustes › Reparaciones."
)

# QA final: Reconnect never starts Home Assistant's re-authentication (its
# own "Authentication expired" note): a key is pasted in the fix flow; a
# sign-in is changed with the entry's Reconfigure.
_flow = S["issues"]["home_blocked"]["fix_flow"]
_first = _flow["step"]["init"]["description"].split("\n\n", 1)[0]
_flow["step"]["init"] = {
    "title": S["config"]["step"]["reauth_home"]["title"],
    "description": _first
    + "\n\n"
    + "Pega una clave de API de lectura + escritura de un propietario o administrador de la organización. Home Assistant vuelve a preguntar a WatchFor al momento.",
    "data": {"api_key": S["config"]["step"]["api_key"]["data"]["api_key"]},
}
_flow["error"] = {
    "invalid_auth": S["config"]["error"]["invalid_auth"],
    "cannot_connect": S["config"]["error"]["cannot_connect"],
    "wrong_organization": S["config"]["abort"]["wrong_organization"],
    "read_only": "Esa clave solo puede leer. Crea una clave de lectura + escritura como propietario o administrador.",
}
_flow["abort"].pop("reconnect_started")
_flow["abort"]["reconnect_reconfigure"] = (
    "Vuelve a conectar para que WatchFor pueda añadir esta casa: abre [WatchFor en Ajustes › Dispositivos y servicios]({url}), elige ⋮ › **Reconfigurar** e inicia sesión como propietario o administrador de la organización."
)
S["config"]["step"].pop("reauth_home")

# 0.7.1: one set of checks for a watch (Configure and the dashboard's editor).
S["options"]["error"]["value_number"] = "Escribe un número, como 20 o 4,5."
S["options"]["error"]["value_required"] = "Rellena este campo."
S["options"]["error"]["too_long"] = "Es demasiado largo. Acórtalo."

# 0.7.3: WatchFor no longer adds a dashboard itself (HACS review). Setup says
# how to add it, in Home Assistant's own words for the buttons.
_DASHBOARD_TIP = "**Tu panel de WatchFor:** abre [Configuración › Paneles de control](/config/lovelace/dashboards), pulsa **Añadir panel de control**, elige **WatchFor** y pulsa **Crear**. Se crea solo a partir de esta casa."
for _step in (S["config"]["step"]["package"], S["options"]["step"]["monitors"]):
    _step["data"].pop("sidebar_dashboard")
    _step["data_description"].pop("sidebar_dashboard")
S["options"]["step"]["init"]["menu_option_descriptions"]["monitors"] = (
    "Qué monitores de WatchFor se convierten aquí en dispositivos."
)
_visible = S["options"]["step"]["monitors"]["data_description"]
assert "el panel de la barra lateral" in _visible["monitors_visible_to"]
_visible["monitors_visible_to"] = _visible["monitors_visible_to"].replace(
    "el panel de la barra lateral", "el panel de WatchFor"
)
for _key, _text in S["config"]["create_entry"].items():
    _head, _sep, _rest = _text.partition("\n\n")
    S["config"]["create_entry"][_key] = _head + "\n\n" + _DASHBOARD_TIP + _sep + _rest

if __name__ == "__main__":
    write_language("es", S)
