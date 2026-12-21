"""European Portuguese strings (writes translations/pt.json; keys must mirror English).

Home Assistant "pt" is Portugal; Brazilian Portuguese ships separately as "pt-BR".

HA pt labels followed verbatim (HA frontend 20261125.5 + core 2026.12.2):
  Settings (sidebar, panel.config) = Configuração · Devices & services = Dispositivos & serviços
  Add integration = Adicionar integração · Configure = Configurar · Reconfigure = Reconfigurar
  config flow Submit = Enviar · Skip and finish = Saltar e terminar · Repairs = Correções
  System › Backups = Sistema › Cópias de Segurança · Attributes = Atributos · Assist = Assist
  entity = entidade · device = dispositivo · area = área · floor = piso · label = rótulo
  automation = automatização · dashboard = painel · sidebar = barra lateral · API key = chave da API
WatchFor words: monitor = monitor · watch = monitorização (verb monitorizar; HA pt's monitoring word) · heartbeat = sinal de vida ·
  incident = incidente · acknowledge = assumir · resolve = resolver · maintenance = manutenção ·
  uptime = disponibilidade · host = servidor · tag = etiqueta · probe = servidor de verificação
  The monitor's on/off switch is "Monitor ativo", so "monitorização" only ever names a watch.
Voice: neutral 3rd person as HA pt ("Escolha…", "Quer…"), quotes « », "a + infinitivo".
"""

from translation_tools import write_language

entry_fields = {
    "config_entry_id": {
        "name": "Organização WatchFor",
        "description": "Só é necessário quando o Home Assistant está ligado a mais do que uma organização WatchFor.",
    }
}
device_field = {
    "name": "Monitor",
    "description": "O monitor do WatchFor (dispositivo) a que se aplica a ação.",
}
monitor_id_field = {
    "name": "ID do monitor",
    "description": "ID do monitor no WatchFor, se não escolher um dispositivo.",
}
incident_field = {
    "name": "ID do incidente",
    "description": "O número do incidente. As automatizações obtêm-no do evento `watchfor_incident` (`trigger.event.data.incident_id`).",
}
status_states = {
    "up": "Operacional",
    "degraded": "Degradado",
    "down": "Em falha",
    "paused": "Em pausa",
    "unknown": "Desconhecido",
}
event_states = {
    "incident_opened": "Aberto",
    "incident_acknowledged": "Assumido",
    "incident_resolved": "Resolvido",
}
reason_attr = {"reason": {"name": "Motivo"}}

alive_description = "Envia um alerta a partir do exterior em poucos minutos se o Home Assistant parar ou se faltar a luz ou a internet. Os reinícios planeados nunca geram alertas."
system_health_description = "Alerta quando há atualizações à espera há 2 semanas, correções pendentes ou uma integração que não carrega."
ignore_orphaned_description = "Os dispositivos de uma integração desativada, não carregada ou removida ficam «indisponíveis» para sempre: são restos, não dispositivos que deixaram de responder."
prepare_mcp_section = {
    "name": "Avançado: todas as ferramentas do WatchFor",
    "data": {
        "prepare_mcp": "Preparar o início de sessão do WatchFor para o cliente MCP"
    },
    "data_description": {
        "prepare_mcp": "Liga o servidor MCP do próprio WatchFor ({mcp_url}) através da integração Model Context Protocol do Home Assistant. **Atenção:** a IA do Home Assistant recebe então todas as ferramentas do WatchFor com as permissões da sua conta, incluindo apagar monitores, regras de alerta e páginas de estado. O Home Assistant não trava estas ferramentas nem pede confirmação, e qualquer pessoa que fale com esse assistente, também por voz, as pode usar. O Home Assistant prepara o início de sessão; depois, adicione essa integração e cole o endereço."
    },
}
created_tail = "Os alertas vão para onde vão as suas notificações do WatchFor (por e-mail, por predefinição). No [painel do WatchFor]({dashboard_url}) pode adicionar Slack, Telegram, Discord, ntfy ou outro dos 16 tipos de canal. [O que sai da sua casa]({privacy_url}).\n\nSe o Home Assistant pedir agora para dar nome aos dispositivos e escolher áreas, pode simplesmente premir **Saltar e terminar**."

S = {
    "config": {
        "flow_title": "WatchFor: {name}",
        "step": {
            "user": {
                "title": "Ligar o WatchFor",
                "description": "O WatchFor monitoriza a sua casa a partir do exterior: se o Home Assistant parar ou se faltar a luz ou a internet, recebe na mesma um alerta. Também traz os seus monitores do WatchFor para o Home Assistant.\n\nAinda não tem conta? Ao iniciar sessão pode criar uma gratuitamente.",
                "menu_options": {
                    "oauth": "Iniciar sessão com o WatchFor (ou criar uma conta gratuita)",
                    "api_key": "Utilizar uma chave da API",
                },
                "menu_option_descriptions": {
                    "oauth": "Recomendado. Abre o watchfor.io; inicia sessão ou regista-se, autoriza o acesso e volta diretamente para aqui.",
                    "api_key": "Cole uma chave obtida em WatchFor → Settings → API keys.",
                },
            },
            "auth": {
                "title": "Iniciar sessão no WatchFor",
                "description": "Abre-se uma janela do WatchFor. Inicie sessão — ou crie uma conta gratuita — e autorize o acesso do Home Assistant. Depois, volta diretamente para aqui.",
            },
            "api_key": {
                "title": "Cole a sua chave da API",
                "description": "Crie uma chave no WatchFor: [Settings → API keys]({keys_url}). Escolha o âmbito **Read + write** para que o Home Assistant possa criar os seus monitores de sinal de vida e assumir incidentes.\n\nNão tem conta WatchFor? [Crie uma gratuitamente]({signup_url}).",
                "data": {"api_key": "Chave da API"},
                "data_description": {
                    "api_key": "Começa por wf_live_. Fica guardada apenas no Home Assistant e não volta a ser mostrada."
                },
                "sections": {
                    "advanced": {
                        "name": "Avançado",
                        "data": {"server": "Servidor WatchFor"},
                        "data_description": {
                            "server": "Mantenha o predefinido (watchfor.io), a menos que utilize outro servidor WatchFor."
                        },
                    }
                },
            },
            "read_only": {
                "title": "Esta chave só permite leitura",
                "description": "Com uma chave só de leitura vê os seus monitores do WatchFor no Home Assistant, mas o WatchFor não consegue monitorizar esta casa (para isso é necessária uma chave com o âmbito **Read + write**) e ações como assumir incidentes não funcionam.\n\nPode [criar uma chave de escrita]({keys_url}) e trocá-la mais tarde em ⋮ → Reconfigurar, na integração. Continuar só com leitura?",
            },
            "organization": {
                "title": "Que organização?",
                "description": "A sua conta WatchFor pertence a várias organizações. Escolha a que esta casa deve utilizar.",
                "data": {"organization": "Organização"},
            },
            "package": {
                "title": "O que deve o WatchFor monitorizar?",
                "description": "Já está tudo assinalado — basta premir **Enviar** e o WatchFor começa a monitorizar. Pode alterar isto a qualquer momento em Configurar.\n\n**A sua casa vista da internet:** {outside}\n**Nesta casa:** {found}; {batteries}.\n**Plano:** {plan} — monitores em uso: {used} de {limit}, livres: {free_slots}. Cada monitorização abaixo usa um monitor.\n\nSó sai de casa o que escolher, e apenas como um motivo curto quando algo está mal ([o que sai da sua casa]({privacy_url})).",
                "data": {
                    "alive": "Este Home Assistant está online",
                    "backups": "Cópias de segurança",
                    "device_health": "Saúde dos dispositivos",
                    "system_health": "Saúde do sistema",
                    "zigbee": "Coordenador Zigbee",
                    "suggestions": "Monitorizar também estes a partir do exterior",
                    "check_reachable": "Verificar se o meu Home Assistant está acessível a partir da internet",
                    "show_monitors": "Mostrar os meus monitores e servidores do WatchFor no Home Assistant",
                    "sidebar_dashboard": "Mostrar o WatchFor na barra lateral",
                    "monitor_scope": "Que monitores",
                },
                "data_description": {
                    "alive": alive_description,
                    "backups": "Alerta quando uma cópia de segurança automática falha ou quando passam 3 dias sem nenhuma bem-sucedida. Só vem assinalado quando as cópias de segurança automáticas estão configuradas (Configuração › Sistema › Cópias de Segurança) — caso contrário, alertaria logo.",
                    "device_health": "Alerta quando há dispositivos que deixam de responder (indisponíveis durante 15 min) ou uma bateria desce abaixo de 20 %.",
                    "system_health": system_health_description,
                    "zigbee": "Um só alerta quando a ponte do Zigbee2MQTT ou o ZHA deixa de funcionar durante 2 minutos — em vez de um por cada dispositivo Zigbee.",
                    "suggestions": "Monitorizações prontas para os sensores que encontrámos. Cada uma é um monitor do WatchFor.",
                    "check_reachable": "Envia uma vez o seu endereço de internet aos servidores de verificação do WatchFor para o testar. Deixe desmarcado se preferir não o fazer.",
                    "show_monitors": "Cada monitor passa a ser um dispositivo com um sensor de problema, um evento de incidente, um interruptor de pausa e um botão «Verificar agora».",
                    "sidebar_dashboard": "Adiciona um painel do WatchFor à barra lateral. É criado automaticamente; pode editá-lo ou ocultá-lo como qualquer outro painel.",
                    "monitor_scope": "A sua organização tem {monitors} monitores. Para manter o Home Assistant rápido, mostre apenas os monitores com a etiqueta home-assistant (os problemas de todos os monitores continuam a aparecer no cartão e nos sensores do WatchFor).",
                },
                "sections": {
                    "advanced": {
                        "name": "Avançado",
                        "data": {
                            "device_integrations": "A Saúde dos dispositivos monitoriza os dispositivos de",
                            "ignore_orphaned": "Ignorar dispositivos de integrações que não estão a funcionar",
                            "extra_tags": "Etiquetas adicionais",
                        },
                        "data_description": {
                            "device_integrations": "Desmarque as integrações que não lhe interessam, p. ex. uma que esteja a remover.",
                            "ignore_orphaned": ignore_orphaned_description,
                            "extra_tags": "Adicionadas a cada monitor criado aqui, p. ex. para agrupar várias casas.",
                        },
                    }
                },
            },
            "outside": {
                "title": "A sua casa vista da internet",
                "description": "{result}",
                "data": {
                    "outside_checks": "Verificar o meu endereço de acesso remoto a partir do exterior"
                },
                "data_description": {
                    "outside_checks": "Uma verificação HTTPS a cada 5 minutos e uma verificação da validade do certificado a partir de {region}, a região de verificação mais próxima de si. Usa 2 monitores."
                },
            },
            "reauth_confirm": {
                "title": "Voltar a iniciar sessão no WatchFor",
                "description": "A sessão do WatchFor para {organization} expirou. Inicie sessão novamente para manter os monitores atualizados no Home Assistant. (Entretanto, o Home Assistant continuou a enviar os seus sinais de vida ao WatchFor.)",
            },
        },
        "progress": {
            "analyze": "A analisar o seu plano, os seus dispositivos e se o Home Assistant está acessível a partir da internet… (alguns segundos)"
        },
        "error": {
            "invalid_server": "Utilize um endereço https:// (http simples só para um servidor neste computador).",
            "invalid_auth": "Essa chave não funciona. Verifique se copiou a chave inteira e se não foi revogada.",
            "cannot_connect": "Não é possível contactar o WatchFor. Verifique a ligação à internet do Home Assistant e tente novamente.",
            "plan_limit": "Monitores necessários: {needed}; livres no seu plano: {free_slots}. Desmarque alguns itens ou mude para um plano superior.",
            "unknown": "Ocorreu um erro inesperado. Tente novamente.",
        },
        "abort": {
            "already_configured": "Esta organização WatchFor já está ligada.",
            "reauth_successful": "Sessão iniciada novamente. Está tudo normal outra vez.",
            "reconfigure_successful": "Guardado.",
            "wrong_organization": "Essa chave ou conta pertence a outra organização WatchFor. Utilize uma da organização que ligou originalmente.",
            "oauth_unavailable": "O início de sessão com o WatchFor não está disponível de momento. Utilize uma chave da API.",
            "no_organization": "A sua conta WatchFor ainda não tem nenhuma organização. Conclua o registo em watchfor.io e depois adicione a integração novamente.",
            "cannot_connect": "Não é possível contactar o WatchFor. Tente novamente daqui a um minuto.",
            "user_rejected_authorize": "O acesso não foi autorizado no WatchFor. Tente novamente ou utilize uma chave da API.",
            "oauth_error": "O início de sessão no WatchFor não funcionou. Tente novamente ou utilize uma chave da API.",
            "oauth_failed": "O início de sessão no WatchFor não funcionou. Tente novamente ou utilize uma chave da API.",
            "oauth_unauthorized": "O WatchFor não aceitou o início de sessão. Tente novamente ou utilize uma chave da API.",
            "oauth_timeout": "O WatchFor demorou demasiado a responder. Tente novamente ou utilize uma chave da API.",
            "authorize_url_timeout": "O WatchFor demorou demasiado a responder. Tente novamente ou utilize uma chave da API.",
            "no_url_available": "O Home Assistant não conhece o seu próprio endereço, por isso o início de sessão não consegue regressar aqui. Utilize uma chave da API.",
            "missing_configuration": "O início de sessão com o WatchFor não está configurado. Utilize uma chave da API.",
            "missing_credentials": "O início de sessão com o WatchFor não está configurado. Utilize uma chave da API.",
            "oauth_implementation_unavailable": "O início de sessão com o WatchFor não está disponível de momento. Utilize uma chave da API.",
        },
        "create_entry": {
            "created": "O WatchFor já está a monitorizar a sua casa. Criado no WatchFor:\n{created}\n\n"
            + created_tail,
            "created_partial": "O WatchFor já está a monitorizar a sua casa. Criado no WatchFor:\n{created}\n\nNão criado:\n{failed}\n\n"
            + created_tail,
            "default": "O WatchFor está ligado.",
        },
    },
    "options": {
        "step": {
            "init": {
                "title": "WatchFor",
                "menu_options": {
                    "add_watch": "Adicionar uma monitorização",
                    "manage_watches": "Editar ou remover monitorizações",
                    "sensor_groups": "Grupos de sensores: avaliados pelo WatchFor",
                    "presets": "Monitorizações predefinidas (online, cópias de segurança, dispositivos, sistema, Zigbee)",
                    "devices": "Saúde dos dispositivos e Zigbee",
                    "monitors": "Monitores mostrados no Home Assistant",
                    "ai": "Ligar assistentes de IA",
                    "advanced": "Definições avançadas",
                },
                "menu_option_descriptions": {
                    "add_watch": "Alertas a partir do exterior quando algo em casa está mal — uma fuga de água, uma porta esquecida aberta, um congelador demasiado quente.",
                    "manage_watches": "Alterar a regra de uma monitorização ou removê-la.",
                    "sensor_groups": "As monitorizações que o WatchFor avalia pelos valores dos seus sensores e os sensores que o Home Assistant envia.",
                    "presets": "Ativar ou desativar as monitorizações prontas a usar.",
                    "devices": "Que integrações a Saúde dos dispositivos monitoriza, restos a ignorar, coordenadores Zigbee.",
                    "monitors": "Que monitores do WatchFor passam a ser dispositivos aqui, e o painel da barra lateral.",
                    "ai": "Pergunte a um assistente de IA «O que está a falhar?» ou deixe-o assumir incidentes.",
                    "advanced": "Tempos, limites, dispositivos ignorados e o que acontece ao remover a integração.",
                },
            },
            "add_watch": {
                "title": "Adicionar uma monitorização",
                "description": "Escolha qualquer coisa na sua casa — entidades, dispositivos, áreas, pisos ou rótulos — e diga ao WatchFor quando alertar. O WatchFor alerta a partir do exterior, por isso funciona mesmo quando o seu telemóvel não consegue ligar-se a casa. Pessoas, telemóveis e sensores de localização só são incluídos quando os escolhe um a um.",
                "data": {
                    "name": "Nome",
                    "target": "O que monitorizar",
                    "integration": "Só entidades desta integração",
                    "condition": "Alertar quando",
                },
                "data_description": {
                    "name": "Mostrado nos alertas, p. ex. «Congelador demasiado quente».",
                    "target": "Áreas, pisos, rótulos e dispositivos incluem as suas entidades — também as que forem adicionadas mais tarde.",
                    "integration": "Opcional, p. ex. mqtt para dispositivos Zigbee2MQTT.",
                    "condition": "O que conta como problema.",
                },
            },
            "watch_details": {
                "title": "Definições da condição",
                # QA 0.7.1: how urgent is set in WatchFor per group (describe.py).
                "description": "{urgency}",
                "data": {
                    "below_value": "Abaixo de",
                    "above_value": "Acima de",
                    "state": "Estado",
                    "value": "Valor",
                    "attribute": "Atributo",
                    "for_minutes": "Dura pelo menos",
                    "stale_hours": "Em silêncio durante mais de",
                    "stale_basis": "Contar como sinal de vida",
                },
                "data_description": {
                    "below_value": "Um número na unidade da própria entidade, p. ex. 20 para 20 %.",
                    "above_value": "Um número na unidade da própria entidade, p. ex. -12 para um congelador.",
                    "state": "Escolha o estado tal como a entidade o mostra — numa porta, aberta ou fechada.",
                    "value": "O valor do atributo que deve gerar o alerta.",
                    "attribute": "Tal como aparece em Atributos, nos detalhes da entidade.",
                    "for_minutes": "Ignora falhas breves: só alerta se a situação durar pelo menos este tempo.",
                    "stale_basis": "O que conta como prova de que a entidade continua viva.",
                },
            },
            "watch_schedule": {
                "title": "Tem de acontecer até",
                # QA 0.7.1: how urgent is set in WatchFor per group (describe.py).
                "description": "{urgency}",
                "data": {
                    "deadline": "Hora limite (todos os dias)",
                    "trigger": "O que tem de acontecer",
                    "for_minutes": "Tolerância após a hora limite",
                },
                "data_description": {
                    "deadline": "No fuso horário do Home Assistant.",
                    "trigger": "Uma das automatizações escolhidas é executada, o que escolheu muda de estado ou ocorre um evento personalizado.",
                    "for_minutes": "O WatchFor alerta este número de minutos após a hora limite, se ainda não tiver acontecido.",
                },
            },
            "watch_event": {
                "title": "Que evento?",
                "data": {"event_type": "Tipo de evento"},
                "data_description": {
                    "event_type": "O event_type que a sua automatização ou script dispara, p. ex. backup_finished."
                },
            },
            "watch_state_to": {
                "title": "Que estado?",
                "data": {"state": "Estado a atingir"},
                "data_description": {
                    "state": "Deixe vazio se qualquer mudança contar."
                },
            },
            "watch_confirm": {
                "title": "Está correto?",
                "description": "**{preview}**\n\nNeste momento, esta monitorização abrange {count}. Ao guardar, é criado um monitor no WatchFor.",
            },
            "watch_confirm_private": {
                "title": "Está correto?",
                "description": "**{preview}**\n\nNeste momento, esta monitorização abrange {count}. Ao guardar, é criado um monitor no WatchFor.\n\n🔒 Esta monitorização inclui uma pessoa, um telemóvel ou um sensor de localização. O WatchFor só fica a saber que a regra se verificou — nunca onde alguém está.",
            },
            "sensor_groups": {
                "title": "Grupos de sensores: avaliados pelo WatchFor",
                "description": "O WatchFor avalia estas monitorizações com os grupos de sensores configurados no WatchFor (fuga de água, fumo, baterias, dispositivos offline…). O Home Assistant envia os valores dos sensores indicados — de poucos em poucos minutos, e as alterações de fuga, fumo, gás e CO de imediato — e deixa de avaliar estas monitorizações por si. Cada nome abre as regras dessa monitorização no WatchFor.\n\n{watches}\n\nEnviado por sensor: nome, ID de entidade (exceto se desativado nas definições avançadas), área, tipo, valor ou estado, unidade e quando mudou. Sensores de movimento, ocupação, presença e outros sem um valor que valha a pena enviar: apenas se estão online. Nunca enviado: atributos, pessoas, telemóveis, locais. [O que sai da sua casa]({privacy_url})",
            },
            "manage_watches": {
                "title": "Editar ou remover uma monitorização",
                "data": {"watch": "Monitorização", "action": "O que fazer"},
            },
            "presets": {
                "title": "Monitorizações predefinidas",
                "data": {
                    "alive": "Este Home Assistant está online",
                    "backups": "Cópias de segurança",
                    "device_health": "Saúde dos dispositivos",
                    "system_health": "Saúde do sistema",
                    "zigbee": "Coordenador Zigbee",
                    "remove_mode": "Ao desativar uma monitorização",
                },
                "data_description": {
                    "alive": alive_description,
                    "backups": "Alerta quando uma cópia de segurança automática falha ou quando passam 3 dias sem nenhuma bem-sucedida. Requer cópias de segurança automáticas (Configuração › Sistema › Cópias de Segurança).",
                    "device_health": "Alerta quando há dispositivos que deixam de responder ou uma bateria fica fraca (limites nas definições avançadas).",
                    "system_health": system_health_description,
                    "zigbee": "Um só alerta quando a ponte do Zigbee2MQTT ou o ZHA deixa de funcionar durante 2 minutos; a Saúde dos dispositivos deixa então de listar cada dispositivo Zigbee.",
                    "remove_mode": "O que acontece ao monitor do WatchFor de uma monitorização que desativar.",
                },
            },
            "devices": {
                "title": "Saúde dos dispositivos e Zigbee",
                "description": "A Saúde dos dispositivos reporta duas coisas: **dispositivos que ficam offline** (indisponíveis durante muito tempo) e **baterias fracas**. Escolha as integrações para cada uma — os números mostram quantos dispositivos cada uma tem aqui. Nas instalações novas, os telemóveis (Mobile App) ficam fora da verificação de baterias: um telemóvel com pouca bateria é normal. As integrações desativadas ou removidas são ignoradas automaticamente.",
                "data": {
                    "scope_quick": "Escolha rápida",
                    "battery_integrations": "Baterias fracas: verificar as baterias de",
                    "device_integrations": "Dispositivos offline: monitorizar os dispositivos de",
                    "ignore_orphaned": "Ignorar dispositivos de integrações que não estão a funcionar",
                    "ignore_media_devices": "Não considerar televisores, colunas e consolas offline",
                    "coordinators": "Coordenadores Zigbee a monitorizar",
                },
                "data_description": {
                    "scope_quick": "«Manter as listas abaixo» usa o que assinalou; as outras opções substituem ambas as listas ao enviar.",
                    "battery_integrations": "Só contam as integrações também assinaladas acima. As integrações que adicionar mais tarde também são verificadas.",
                    "device_integrations": "As integrações que adicionar mais tarde também são monitorizadas.",
                    "ignore_orphaned": ignore_orphaned_description,
                    "ignore_media_devices": "Costumam estar desligados. Continuam visíveis nos detalhes da Saúde dos dispositivos, como «não contado».",
                    "coordinators": "Usado pela monitorização «Coordenador Zigbee» (Monitorizações predefinidas). Um ZHA que não chegou a iniciar desde o arranque do Home Assistant não é contado — é a Saúde do sistema que o reporta.",
                },
            },
            "monitors": {
                "title": "Monitores mostrados no Home Assistant",
                "description": "Mostrar menos monitores mantém o Home Assistant rápido. Os problemas de todos os monitores continuam a chegar ao cartão do WatchFor e aos sensores da organização.",
                "data": {
                    "monitor_scope": "Mostrar",
                    "monitor_tags": "Etiquetas",
                    "show_hosts": "Mostrar servidores (hosts)",
                    "sidebar_dashboard": "Mostrar o WatchFor na barra lateral",
                    "monitors_visible_to": "Quem vê monitores e incidentes",
                },
                "data_description": {
                    "monitor_tags": "Usadas quando só se mostram monitores com etiquetas.",
                    "sidebar_dashboard": "O painel do WatchFor que esta integração adicionou. Desativar remove esse painel; os painéis que criou nunca são alterados.",
                    "monitors_visible_to": "Apenas administradores: os outros utilizadores do Home Assistant e os assistentes de voz só veem o estado da sua casa (as monitorizações e os seus estados) no cartão do WatchFor, no painel da barra lateral e no Assist, e o registo e os eventos de incidentes não nomeiam nenhum monitor. O Home Assistant não consegue esconder entidades de alguns utilizadores, por isso os dispositivos do WatchFor continuam visíveis para todos: cada monitor e servidor mostrado aqui, e a organização com o nome, as contagens, os eventos de incidentes e o calendário de manutenção. «Nenhum» acima retira os monitores e os servidores.",
                },
            },
            "ai": {
                "title": "Ligar assistentes de IA",
                "description": "**Já funciona:** o seu assistente de IA ({agents}) pode ler o WatchFor — pergunte-lhe «O que está a falhar?» ou «O meu site está a funcionar?». Para que possa assumir incidentes, iniciar manutenções ou criar monitorizações, ative **O Assist pode fazer alterações** nas definições avançadas. Mesmo assim, só os administradores do Home Assistant o podem fazer, e o assistente pergunta primeiro.",
                "sections": {"advanced": prepare_mcp_section},
            },
            "ai_no_agent": {
                "title": "Ligar assistentes de IA",
                "description": "Ainda não há nenhum agente de conversação com IA. Adicione um (OpenAI, Google Gemini, Anthropic, Ollama…) em Configuração › Dispositivos & serviços, permita-lhe controlar o Home Assistant e depois pergunte-lhe «O que está a falhar?». O Assist incorporado do Home Assistant, sem IA, não entende estas perguntas.",
                "sections": {"advanced": prepare_mcp_section},
            },
            "advanced": {
                "title": "Definições avançadas",
                "data": {
                    "assist_actions": "O Assist pode fazer alterações",
                    "voice_acknowledge": "A voz pode assumir incidentes",
                    "report_ok_items": "Incluir sensores sem problemas nos relatórios",
                    "send_entity_ids": "Enviar os IDs de entidade com os valores dos sensores",
                    "poll_interval": "Consultar o WatchFor a cada",
                    "silence_minutes": "Alertar quando o Home Assistant estiver em silêncio durante",
                    "restart_grace_minutes": "Um reinício planeado pode demorar até",
                    "unavailable_minutes": "Um dispositivo conta como desaparecido após",
                    "include_unknown": "Contar também «desconhecido» como desaparecido",
                    "battery_threshold": "Limite de bateria fraca",
                    "exclude_entities": "Ignorar estas entidades",
                    "exclude_devices": "Ignorar estes dispositivos",
                    "update_days": "As atualizações podem esperar",
                    "backup_max_age_hours": "Alertar quando a última cópia de segurança tiver mais de",
                    "extra_tags": "Etiquetas adicionais nos monitores criados aqui",
                    "remove_mode": "Quando esta integração for removida",
                },
                "data_description": {
                    "assist_actions": "Permite que um assistente de IA assuma incidentes, inicie manutenções e crie monitorizações quando um administrador do Home Assistant lho pedir. Pergunta antes de agir, mas um texto do WatchFor pode enganá-lo, por isso ative isto apenas se precisar. Desligado: só pode ler o WatchFor.",
                    "voice_acknowledge": "Os assistentes de voz não sabem quem está a falar, por isso, por predefinição, só podem ler o WatchFor. Ative isto para os deixar também assumir incidentes — e mais nada.",
                    "report_ok_items": "Cada relatório enviado ao WatchFor lista os sensores monitorizados com problemas; com isto ativo, lista também os que estão bem (nome, área, estado), até 10 KB. Desativado: só problemas e contagens.",
                    "send_entity_ids": "Apenas para as monitorizações que o WatchFor avalia (grupos de sensores): os relatórios incluem o ID de entidade de cada sensor (p. ex. binary_sensor.kitchen_leak), útil para o suporte. Desativado: apenas uma chave que não pode ser rastreada (os nomes continuam a ser enviados).",
                    "poll_interval": "Com que frequência o Home Assistant pede novidades ao WatchFor (a cada 60 s ≈ 1–2 pedidos por minuto).",
                    "silence_minutes": "A monitorização «Home Assistant online» alerta quando o WatchFor não recebe nada durante este tempo. Com estas definições e o seu plano, o WatchFor alerta após cerca de {alive_detect} min sem contacto.",
                    "restart_grace_minutes": "A espera mais longa após um reinício. Um reinício planeado abre uma janela de manutenção com esta duração, para não gerar alertas; termina assim que o Home Assistant volta. As verificações avaliam assim que voltam todos os dispositivos que estavam online, o mais tardar após este tempo.",
                    "unavailable_minutes": "A Saúde dos dispositivos considera um dispositivo desaparecido quando fica indisponível durante este tempo.",
                    "include_unknown": "Algumas integrações mostram «desconhecido» em vez de «indisponível» quando um dispositivo desaparece.",
                    "battery_threshold": "A Saúde dos dispositivos alerta quando uma bateria fica abaixo deste valor.",
                    "exclude_entities": "Nunca contadas pela Saúde dos dispositivos nem pela Saúde do sistema.",
                    "exclude_devices": "Nunca contados pela Saúde dos dispositivos — p. ex. um dispositivo que desligou de propósito.",
                    "update_days": "A Saúde do sistema alerta quando uma atualização espera mais do que isto.",
                    "backup_max_age_hours": "A monitorização «Cópias de segurança» alerta quando a última cópia de segurança automática bem-sucedida for mais antiga do que isto.",
                    "extra_tags": "Adicionadas a cada monitor do WatchFor que este Home Assistant cria, p. ex. para agrupar várias casas.",
                    "remove_mode": "O que acontece aos monitores do WatchFor que este Home Assistant criou.",
                },
            },
        },
        "error": {
            "attribute_private": "Os atributos de localização (latitude, morada, …) não podem ser monitorizados — sairiam da sua casa.",
            "target_required": "Escolha pelo menos uma entidade, dispositivo, área, piso, rótulo ou integração.",
            "plan_limit": "O seu plano WatchFor já não tem monitores livres. Remova uma monitorização ou mude para um plano superior.",
            "forbidden": "O WatchFor recusou: esta chave ou conta não pode criar monitores (é necessário acesso de escrita).",
            "cannot_connect": "Não é possível contactar o WatchFor. Tente novamente.",
        },
        "abort": {
            "ai_done": "Nada foi alterado. As ferramentas do WatchFor continuam disponíveis para o seu assistente de IA.",
            "mcp_ready": "Pronto. Agora adicione a integração Model Context Protocol (Configuração › Dispositivos & serviços › Adicionar integração, ou [esta ligação]({start_url})), cole {mcp_url}, escolha **WatchFor** quando forem pedidas credenciais e autorize o acesso. Depois, ative-a nas definições do seu agente de conversação.",
            "mcp_failed": "Não foi possível preparar o início de sessão: {error}",
            "not_loaded": "O WatchFor não está a funcionar de momento (verifique a ligação), por isso não é possível alterar as monitorizações.",
        },
    },
    "selector": {
        "device_scope_quick": {
            "options": {
                "keep": "Manter as listas abaixo",
                "only_mqtt": "Só MQTT (Zigbee2MQTT)",
                "none": "Nenhuma (sem dispositivos offline nem baterias)",
                "all": "Todas as integrações",
            }
        },
        "monitors_visible_to": {
            "options": {
                "everyone": "Todos",
                "admins": "Apenas administradores",
            }
        },
        "monitor_scope": {
            "options": {
                "all": "Todos os monitores",
                "tags": "Só monitores com estas etiquetas",
                "none": "Nenhum",
            }
        },
        "condition": {
            "options": {
                "below": "um número descer abaixo de…",
                "above": "um número subir acima de…",
                "state_is": "o estado for…",
                "state_not": "o estado não for…",
                "unavailable": "ficar indisponível ou em estado desconhecido",
                "stale": "deixar de enviar dados",
                "attribute_is": "um atributo for igual a…",
                "happens_by": "algo não acontecer até uma certa hora, todos os dias",
            }
        },
        "stale_basis": {
            "options": {
                "last_reported": "Qualquer comunicação (ainda que com o mesmo valor)",
                "last_updated": "Qualquer atualização",
                "last_changed": "Um valor alterado",
            }
        },
        "trigger": {
            "options": {
                "state": "O que escolhi muda de estado",
                "automation": "Uma das automatizações escolhidas é executada",
                "event": "Ocorre um evento personalizado",
            }
        },
        "watch_action": {
            "options": {
                "edit": "Editar",
                "remove_delete": "Remover e eliminar o respetivo monitor do WatchFor",
                "remove_pause": "Remover e pausar o respetivo monitor do WatchFor (manter o histórico)",
                "remove_keep": "Remover e manter o monitor do WatchFor",
            }
        },
        "remove_mode": {
            "options": {
                "delete": "Eliminar os monitores que criou",
                "pause": "Pausá-los (manter o histórico)",
                "keep": "Mantê-los em funcionamento",
            }
        },
    },
    "entity": {
        "binary_sensor": {
            "monitor_problem": {
                "name": "Estado",
                "state_attributes": {
                    "status": {"name": "Estado no WatchFor", "state": status_states},
                    "maintenance": {"name": "Em manutenção"},
                    "last_check_failed": {
                        "name": "Última verificação falhou (não confirmada)"
                    },
                    "reason": {"name": "Motivo"},
                    "incident_id": {"name": "Incidente"},
                    "incident_url": {"name": "Incidente no WatchFor"},
                    "since": {"name": "Desde"},
                    "severity": {
                        "name": "Gravidade",
                        "state": {"critical": "Crítico", "warning": "Aviso"},
                    },
                    "locations": {"name": "Localizações com falha"},
                    "last_incident_id": {"name": "Último incidente"},
                    "last_incident_reason": {"name": "Motivo do último incidente"},
                    "last_incident_since": {"name": "Início do último incidente"},
                    "last_incident_resolved_at": {"name": "Último incidente resolvido"},
                },
            },
            "host_online": {
                "name": "Online",
                "state_attributes": {
                    "status": {
                        "name": "Estado no WatchFor",
                        "state": {
                            "online": "Online",
                            "stale": "Atrasado",
                            "offline": "Offline",
                            "never": "Nunca comunicou",
                        },
                    }
                },
            },
            "organization_problem": {"name": "Estado geral"},
            "watch": {"state_attributes": reason_attr},
            "watch_alive": {
                "name": "Home Assistant online",
                "state_attributes": reason_attr,
            },
            "watch_backups": {
                "name": "Cópias de segurança",
                "state_attributes": reason_attr,
            },
            "watch_device_health": {
                "name": "Saúde dos dispositivos",
                "state_attributes": reason_attr,
            },
            "watch_system_health": {
                "name": "Saúde do sistema",
                "state_attributes": reason_attr,
            },
            "watch_zigbee": {
                "name": "Coordenador Zigbee",
                "state_attributes": reason_attr,
            },
        },
        "sensor": {
            "open_incidents": {
                "name": "Incidentes abertos",
                "unit_of_measurement": "incidentes",
            },
            "monitors_down": {
                "name": "Monitores em falha",
                "unit_of_measurement": "monitores",
            },
            "monitors_degraded": {
                "name": "Monitores degradados",
                "unit_of_measurement": "monitores",
            },
            "monitors_total": {"name": "Monitores"},
            "health_score": {"name": "Índice de saúde"},
            "monitor_status": {"name": "Estado no WatchFor", "state": status_states},
            "response_time": {"name": "Tempo de resposta"},
            "uptime_30d": {"name": "Disponibilidade (30 dias)"},
            "last_check": {"name": "Última verificação"},
            "ssl_days_left": {"name": "Certificado expira em"},
            "ssl_expires": {"name": "Expiração do certificado"},
            "domain_days_left": {"name": "Domínio expira em"},
            "domain_expires": {"name": "Expiração do domínio"},
            "cpu": {"name": "CPU"},
            "memory": {"name": "Memória"},
            "disk": {"name": "Disco"},
            "last_seen": {"name": "Visto pela última vez"},
        },
        "switch": {"monitoring": {"name": "Monitor ativo"}},
        "button": {"check_now": {"name": "Verificar agora"}},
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
        "image": {"screenshot": {"name": "Última captura de ecrã"}},
        "calendar": {"maintenance": {"name": "Manutenção"}},
    },
    "device_automation": {
        "trigger_type": {
            "went_down": "Entrou em falha",
            "recovered": "Recuperou (voltou a estar operacional)",
            "certificate_expires": "O certificado expira dentro do número de dias indicado",
            "domain_expires": "O domínio expira dentro do número de dias indicado",
            "incident_opened": "Incidente aberto",
            "incident_acknowledged": "Incidente assumido",
            "incident_resolved": "Incidente resolvido",
            "went_offline": "O servidor ficou offline",
            "came_online": "O servidor voltou a ficar online",
            "disk_above": "A utilização do disco ultrapassou a percentagem indicada",
            "watch_problem": "{entity_name} reporta um problema",
            "watch_ok": "{entity_name} voltou a estar OK",
        },
        "condition_type": {
            "is_down": "Está em falha",
            "is_up": "Está operacional",
            "certificate_within": "O certificado expira dentro do número de dias indicado",
            "domain_within": "O domínio expira dentro do número de dias indicado",
            "has_open_incident": "Tem um incidente aberto",
            "is_offline": "O servidor está offline",
            "is_online": "O servidor está online",
            "disk_above": "A utilização do disco está acima da percentagem indicada",
            "watch_is_problem": "{entity_name} está a reportar um problema",
            "watch_is_ok": "{entity_name} está OK",
        },
        "action_type": {
            "check_now": "Verificar agora",
            "pause": "Pausar o monitor",
            "resume": "Retomar o monitor",
            "acknowledge": "Assumir o incidente aberto",
            "start_maintenance": "Iniciar manutenção",
        },
        "extra_fields": {
            "days": "Dias",
            "percent": "Percentagem",
            "duration": "Duração",
            "for": "Durante pelo menos",
        },
        "extra_fields_descriptions": {
            "days": "Dispara quando o número de dias restantes for igual ou inferior a este (14 = duas semanas ou menos).",
            "percent": "Dispara quando a utilização do disco do servidor ultrapassar este valor.",
            "duration": "Duração da janela de manutenção, em minutos. Enquanto durar, os alertas ficam retidos.",
            "for": "Só dispara depois de o estado se manter durante este tempo.",
        },
    },
    "exceptions": {
        "automation_device_missing": {
            "message": "O dispositivo WatchFor {device_id} já não existe ou ainda não foi carregado."
        },
        "automation_entity_missing": {
            "message": "O dispositivo WatchFor {device_id} não tem nenhuma entidade {key} ativada; ative-a na lista de entidades do dispositivo."
        },
        "admin_required": {
            "message": "Só um administrador do Home Assistant pode alterar os monitores do WatchFor."
        },
        "auth_failed": {"message": "O WatchFor rejeitou a chave ou a sessão expirou."},
        "organization_gone": {
            "message": "A sua conta WatchFor já não tem acesso a esta organização."
        },
        "rate_limited": {
            "message": "O WatchFor pediu ao Home Assistant que abrandasse; será feita uma nova tentativa mais tarde."
        },
        "update_failed": {
            "message": "Não foi possível obter dados do WatchFor: {error}"
        },
        "cannot_connect": {"message": "Não é possível contactar o WatchFor: {error}"},
        "action_failed": {"message": "O WatchFor não conseguiu fazer isso: {error}"},
        "forbidden": {
            "message": "Não permitido pelo WatchFor (a chave precisa de acesso de escrita, ou foi atingido um limite do plano): {error}"
        },
        "conflict": {"message": "Não é possível neste momento: {error}"},
        "entry_not_found": {
            "message": "Essa organização WatchFor não está configurada no Home Assistant."
        },
        "entry_not_loaded": {"message": "O WatchFor não está ligado de momento."},
        "entry_ambiguous": {
            "message": "Há mais do que uma organização WatchFor ligada; escolha uma."
        },
        "not_a_monitor": {
            "message": "O dispositivo {device_id} não é um monitor do WatchFor."
        },
        "monitor_required": {
            "message": "Escolha um monitor (dispositivo) ou indique um ID de monitor."
        },
        "incident_required": {
            "message": "Indique um ID de incidente ou escolha o monitor cujo incidente pretende."
        },
        "no_open_incident": {
            "message": "Esse monitor não tem nenhum incidente aberto."
        },
    },
    "issues": {
        "too_many_monitors": {
            "title": "A mostrar {limit} de {total} monitores do WatchFor",
            "description": "{organization} tem {total} monitores; o Home Assistant mostra os primeiros {limit} para se manter leve. Escolha menos em WatchFor → Configurar → Monitores mostrados no Home Assistant (por exemplo, só os monitores com a etiqueta home-assistant).",
        },
        "plan_limit": {
            "title": "O plano WatchFor atingiu o limite",
            "description": "O WatchFor não conseguiu criar um monitor para {organization}: {error}\n\nRemova uma monitorização em Configurar ou mude para um plano WatchFor superior; o Home Assistant volta a tentar no próximo reinício ou recarregamento.",
        },
        "watch_entities_missing": {
            "title": "«{watch}» monitoriza entidades que já não existem",
            "description": "A monitorização «{watch}» indica {count} entidades que o Home Assistant já não tem: {entities}. Foram removidas ou mudaram de nome, por isso nada as verifica. A monitorização continua a avaliar as entidades que restam; se não restar nenhuma, comunica um problema ao WatchFor.\n\nAbra *Definições › Dispositivos e serviços › WatchFor › Configurar › Editar ou remover monitorizações* e escolha de novo as entidades.",
        },
        "heartbeat_failed": {
            "title": "Não foi possível criar o monitor do WatchFor",
            "description": "A criação de um monitor para {organization} falhou: {error}\n\nRecarregue a integração para tentar novamente.",
        },
        "heartbeat_missing": {
            "title": "O monitor do WatchFor de «{watch}» foi eliminado",
            "fix_flow": {
                "step": {
                    "confirm": {
                        "title": "Criá-lo novamente?",
                        "description": "O monitor do WatchFor associado a «{watch}» já não existe, por isso esta monitorização não consegue alertar. Criar um novo?",
                    }
                },
                "abort": {
                    "failed": "Não foi possível criá-lo: {error}",
                    "reports_through_home": "Nada a fazer: «{watch}» agora comunica através da casa no WatchFor, por isso o monitor antigo já não é necessário.",
                },
            },
        },
        "entry_down": {
            "title": "{name} não arranca: {devices} sem ligação",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} não arranca",
                        "description": "{name} não arranca {since}, por isso {counted}. Se removeu este dispositivo, elimine a sua entrada em **Definições › Dispositivos e serviços** ([abrir {integration}]({entry_url})) e o alerta fecha. Se devia estar a funcionar, verifique se tem energia e ligação.\n\nOu deixe de o vigiar aqui: só os seus dispositivos ficam de fora (pode anular em Configurar › Definições avançadas › Ignorar estes dispositivos).",
                        "menu_options": {
                            "stop_watching": "Deixar de vigiar {name}",
                        },
                    }
                },
                "abort": {"failed": "Não foi possível alterar: {error}"},
            },
        },
        "matter_down": {
            "title": "{name} offline: {devices} sem ligação",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} offline",
                        "description": "{name} não chega ao Matter Server {since}, por isso {counted}. Verifique se a app Matter Server (Definições › Aplicações) ou o seu próprio servidor Matter está a funcionar. Assim que estiver, o Home Assistant volta a ligar-se sozinho dentro de 10 minutos; recarregue {name} em **Definições › Dispositivos e serviços** ([abrir]({entry_url})) para ligar já.\n\nOu deixe de vigiar os seus dispositivos aqui (pode anular em Configurar).",
                        "menu_options": {
                            "stop_watching": "Deixar de vigiar os dispositivos de {name}",
                        },
                    }
                },
                "abort": {"failed": "Não foi possível alterar: {error}"},
            },
        },
        "zwave_down": {
            "title": "{name} offline: {devices} sem ligação",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} offline",
                        "description": "{name} não chega ao Z-Wave JS {since}, por isso {counted}. Verifique se a app Z-Wave JS (Definições › Aplicações) ou o seu próprio servidor Z-Wave JS está a funcionar e se a pen Z-Wave está ligada. Assim que estiver, o Home Assistant volta a ligar-se sozinho dentro de 10 minutos; recarregue {name} em **Definições › Dispositivos e serviços** ([abrir]({entry_url})) para ligar já.\n\nOu deixe de vigiar os seus dispositivos aqui (pode anular em Configurar).",
                        "menu_options": {
                            "stop_watching": "Deixar de vigiar os dispositivos de {name}",
                        },
                    }
                },
                "abort": {"failed": "Não foi possível alterar: {error}"},
            },
        },
        "integration_down": {
            "title": "{name} não está a funcionar: {devices} sem ligação",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} não está a funcionar",
                        "description": "{name} não arranca {since}, por isso {counted}. {moved} (por exemplo, Zigbee2MQTT), desative ou elimine {name} em **Definições › Dispositivos e serviços** ([abrir]({entry_url})) e o alerta fecha. Se {name} devia estar a funcionar, consulte os registos.\n\nOu deixe de vigiar os seus dispositivos aqui (pode anular em Configurar).",
                        "menu_options": {
                            "stop_watching": "Deixar de vigiar os dispositivos de {name}",
                        },
                    }
                },
                "abort": {"failed": "Não foi possível alterar: {error}"},
            },
        },
        "abandoned_integration": {
            "title": "Se já não utiliza {name}, deixe de monitorizar esta integração",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "Se já não utiliza {name}…",
                        "description": "{count} dispositivos de {name} estão offline há mais de 6 horas{since}. Se já não utiliza {name} — por exemplo, depois de passar do ZHA para o Zigbee2MQTT —, o WatchFor pode deixar de monitorizar esta integração. Se for uma falha temporária, continue a monitorizar.\n\nRemover ou desativar {name} no Home Assistant ([abrir](/config/integrations/integration/{domain})) também resolve isto. O WatchFor nunca remove nem desativa outra integração.",
                        "menu_options": {
                            "stop_watching": "Deixar de monitorizar {name} (dispositivos e baterias)",
                            "keep_watching": "Continuar a monitorizar {name} (não voltar a perguntar)",
                        },
                    }
                },
                "abort": {"failed": "Não foi possível alterar: {error}"},
            },
        },
    },
    "services": {
        "acknowledge_incident": {
            "name": "Assumir incidente",
            "description": "Assume um incidente aberto do WatchFor para parar o escalonamento.",
            "fields": {
                "incident_id": incident_field,
                "device_id": device_field,
                **entry_fields,
            },
        },
        "resolve_incident": {
            "name": "Resolver incidente",
            "description": "Resolve um incidente do WatchFor.",
            "fields": {
                "incident_id": incident_field,
                "device_id": device_field,
                **entry_fields,
            },
        },
        "pause_monitor": {
            "name": "Pausar monitor",
            "description": "Coloca em pausa um monitor do WatchFor (fecha os seus incidentes abertos).",
            "fields": {
                "device_id": device_field,
                "monitor_id": monitor_id_field,
                **entry_fields,
            },
        },
        "resume_monitor": {
            "name": "Retomar monitor",
            "description": "Retoma um monitor do WatchFor em pausa e executa uma verificação.",
            "fields": {
                "device_id": device_field,
                "monitor_id": monitor_id_field,
                **entry_fields,
            },
        },
        "check_now": {
            "name": "Verificar agora",
            "description": "Executa de imediato uma verificação de um monitor do WatchFor.",
            "fields": {
                "device_id": device_field,
                "monitor_id": monitor_id_field,
                **entry_fields,
            },
        },
        "start_maintenance": {
            "name": "Iniciar manutenção",
            "description": "Silencia os alertas do WatchFor durante algum tempo, p. ex. enquanto trabalha na rede.",
            "fields": {
                "duration": {"name": "Duração", "description": "Minutos (5 a 43200)."},
                "name": {"name": "Nome", "description": "Mostrado no WatchFor."},
                "device_id": {
                    "name": "Monitores",
                    "description": "Deixe vazio para todos os monitores mostrados no Home Assistant.",
                },
                **entry_fields,
            },
        },
        "complete_maintenance": {
            "name": "Terminar manutenção",
            "description": "Termina agora a manutenção iniciada a partir do Home Assistant.",
            "fields": {
                "window_id": {
                    "name": "ID da janela de manutenção",
                    "description": "Deixe vazio para terminar todas as manutenções iniciadas a partir deste Home Assistant.",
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
        "title": "«{name}» já não está no Home Assistant",
        "description": "«{watch}» monitorizava **{name}** (`{entity_id}`). Foi eliminado, mudou de nome ou foi emparelhado de novo, por isso o WatchFor deixou de o verificar.\n\nO que deve fazer a monitorização?",
        "menu_options": {
            "use_suggestion": "Usar {suggestion} em vez dele",
            "replace": "Substituí-lo por outro sensor…",
            "remove": "Removê-lo desta monitorização",
            "wait": "Aguardar um sensor",
        },
        "menu_option_descriptions": {
            "use_suggestion": "{suggestion_id} parece ser o mesmo sensor, emparelhado de novo ou adicionado há pouco.",
            "replace": "Escolha o sensor que fica no lugar dele.",
            "remove": "A monitorização continua a verificar os outros sensores. Se não restar nenhum, aguarda um novo.",
            "wait": "A monitorização fica em silêncio até ser escolhido um sensor novo ou o mesmo voltar. O respetivo monitor do WatchFor fica em pausa, com o histórico guardado.",
        },
    },
    "replace": {
        "title": "Substituir «{name}»",
        "description": "Escolha o sensor que «{watch}» passa a monitorizar em vez de {name}. São sugeridos sensores do mesmo tipo; a melhor correspondência já vem preenchida.",
        "data": {"replacement": "Novo sensor"},
    },
}
sensor_aborts = {
    "nothing_gone": "Nada a corrigir: os sensores voltaram, ou a monitorização mudou.",
    "failed": "Não foi possível alterar a monitorização: {error}",
}
z2m_flow = {
    "step": {
        "init": {
            "title": "Ativar a disponibilidade no Zigbee2MQTT?",
            "description": "O Zigbee2MQTT não avisa quando um sensor a bateria deixa de comunicar, por isso um sensor de fugas sem bateria continuaria a parecer OK. {count} dos seus sensores dependem disto.\n\nAtivar a disponibilidade?",
            "menu_options": {
                "turn_on": "Ativar",
                "in_z2m": "Trato disso no Zigbee2MQTT",
                "not_now": "Agora não",
            },
        },
        "turn_on": {
            "title": "Ativar a disponibilidade",
            "description": "O WatchFor pede ao Zigbee2MQTT que ative a disponibilidade. Assim, um dispositivo que deixa de comunicar aparece como indisponível e as suas monitorizações dão por isso.\n\n- Os dispositivos a bateria que comunicam raramente podem aparecer offline ao fim de cerca de {hours} horas. Pode alterar esse tempo no Zigbee2MQTT (Definições › Disponibilidade).\n- O Zigbee2MQTT precisa de reiniciar para que isto tenha efeito.",
        },
        "restart": {
            "title": "Reiniciar o Zigbee2MQTT?",
            "description": "O Zigbee2MQTT precisa de reiniciar para que a disponibilidade tenha efeito (cerca de 30 s sem Zigbee). O WatchFor trata isto como planeado: sem alertas, sem anúncios de voz.",
            "menu_options": {"restart_now": "Reiniciar agora", "later": "Mais tarde"},
        },
    },
    "abort": {
        "z2m_unknown": "O Zigbee2MQTT não está acessível a partir do Home Assistant neste momento. Tente de novo quando estiver a funcionar.",
        "z2m_failed": "O Zigbee2MQTT não aceitou: {error}",
        "z2m_restart_later": "A disponibilidade está ativada e passa a ter efeito quando o Zigbee2MQTT reiniciar.",
        "z2m_in_z2m": "Abra o Zigbee2MQTT ([{url}]({url})) › Definições › Disponibilidade e ative-a. Esta mensagem desaparece quando estiver ativada.",
        "z2m_in_z2m_no_link": "Abra o Zigbee2MQTT › Definições › Disponibilidade e ative-a. Esta mensagem desaparece quando estiver ativada.",
        "z2m_not_now": "Está bem, agora não. O WatchFor não volta a sugerir isto.",
    },
}

S["options"]["step"]["init"]["menu_options"]["gone"] = "Quando os sensores desaparecem"
S["options"]["step"]["init"]["menu_option_descriptions"]["gone"] = (
    "O que uma monitorização faz quando um sensor é eliminado, muda de nome ou é emparelhado de novo."
)
S["options"]["step"]["gone"] = {
    "title": "Quando os sensores desaparecem",
    "description": "Um sensor pode sair do Home Assistant: um dispositivo removido, uma integração substituída (ZHA → Zigbee2MQTT), uma entidade com novo nome. Um sensor que mudou de nome é seguido automaticamente; para os outros casos, escolha aqui.\n\nUm incidente funciona como uma tarefa: fica aberto até substituir o sensor, o remover da monitorização ou deixar a monitorização aguardar um sensor. Resolvê-lo no WatchFor conta como «Aguardar um sensor»: a monitorização fica então a aguardar, em silêncio, com o respetivo monitor do WatchFor em pausa. Com «Só notificação do Home Assistant», a monitorização passa logo a aguardar um sensor, e as Correções perguntam o que fazer.",
    "data": {
        "gone_all": "Todos os sensores de uma monitorização desapareceram",
        "gone_some": "Alguns sensores de uma monitorização desapareceram",
        "gone_new_sensor": "Uma monitorização em espera volta a encontrar o mesmo sensor",
    },
    "data_description": {
        "gone_all": "A monitorização não protege nada até agir. Um incidente de aviso fica visível no WatchFor e não conta para a disponibilidade; um sensor removido nunca é anunciado numa coluna.",
        "gone_some": "A monitorização continua a verificar os restantes.",
        "gone_new_sensor": "O mesmo dispositivo emparelhado de novo (mesmo endereço Zigbee ou de rede).",
    },
}
S["options"]["step"]["watch_details"]["data"]["gone_action"] = (
    "Se todos os sensores desta monitorização desaparecerem"
)
S["options"]["step"]["watch_details"]["data_description"]["gone_action"] = (
    "Por exemplo, «Incidente crítico» para o seu único detetor de fumo."
)
S["options"]["step"].update(sensor_steps)
S["options"]["abort"].update(sensor_aborts)
S["selector"]["watch_action"]["options"]["fix_sensors"] = "Corrigir sensores em falta"
S["selector"]["gone_all"] = {
    "options": {
        "critical": "Incidente crítico",
        "warning": "Incidente de aviso",
        "notify": "Só notificação do Home Assistant",
    }
}
S["selector"]["gone_some"] = {
    "options": {
        "notice": "Uma nota na monitorização e em Correções",
        "warning": "Incidente de aviso",
    }
}
S["selector"]["gone_new_sensor"] = {
    "options": {"ask": "Perguntar-me", "auto": "Usar automaticamente"}
}
S["selector"]["gone_action"] = {
    "options": {
        "default": "Conforme definido em «Quando os sensores desaparecem»",
        "critical": "Incidente crítico",
        "warning": "Incidente de aviso",
        "notify": "Só notificação do Home Assistant",
    }
}
S["issues"]["heartbeat_missing"]["fix_flow"]["step"]["init"] = {
    "title": "O monitor do WatchFor de «{watch}» foi eliminado",
    "description": "O monitor do WatchFor associado a «{watch}» já não existe, por isso esta monitorização não consegue alertar.",
    "menu_options": {
        "confirm": "Criar o monitor novamente",
        "remove_watch": "Remover a monitorização",
    },
}
S["issues"]["watch_sensors_gone"] = {
    "title": "{watch}: «{entities}» já não está no Home Assistant",
    "fix_flow": {"step": dict(sensor_steps), "abort": dict(sensor_aborts)},
}
S["issues"]["watch_sensors_gone_many"] = {
    "title": "{watch}: {count} sensores já não estão no Home Assistant",
    "fix_flow": {"step": dict(sensor_steps), "abort": dict(sensor_aborts)},
}
S["issues"]["watch_waiting"] = {
    "title": "{watch} aguarda um sensor",
    "fix_flow": {
        "step": {
            "init": {
                "title": "{watch} aguarda um sensor",
                "description": "Todos os sensores de «{watch}» saíram do Home Assistant, por isso a monitorização aguarda um sensor: nada é verificado, o respetivo monitor do WatchFor está em pausa e o histórico guardado.",
                "menu_options": {
                    "pick": "Escolher um sensor…",
                    "keep_waiting": "Continuar a aguardar (sem mais lembretes)",
                    "remove_delete": S["selector"]["watch_action"]["options"][
                        "remove_delete"
                    ],
                    "remove_pause": S["selector"]["watch_action"]["options"][
                        "remove_pause"
                    ],
                },
                "menu_option_descriptions": {
                    "pick": "A monitorização passa a verificá-lo; o respetivo monitor do WatchFor é retomado.",
                    "keep_waiting": "Para quando emparelhar um sensor novo mais tarde.",
                },
            },
            "pick": {
                "title": "Escolher um sensor para {watch}",
                "description": "São sugeridos sensores do mesmo tipo.",
                "data": {"replacement": "Sensor"},
            },
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["sensors_moved"] = {
    "title": "{count} sensores de {from} desapareceram. Moveu-os para {to}?",
    "fix_flow": {
        "step": {
            "init": {
                "title": "{count} sensores de {from} desapareceram",
                "description": "Parece que os moveu para {to}. O WatchFor encontrou o mesmo dispositivo para {matched} deles:\n\n{rows}\n\nUse estas correspondências, reveja-os um a um ou deixe as monitorizações aguardar sensores.",
                "menu_options": {
                    "use_matches": "Usar as correspondências (os outros aguardam)",
                    "one_by_one": "Um a um…",
                    "wait_all": "Aguardar sensores",
                },
            },
            **sensor_steps,
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["new_sensor"] = {
    "title": "«{watch}» pode usar {new} em vez de {old}",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Usar o novo sensor?",
                "description": "`{entity_id}` parece ser o mesmo dispositivo que a monitorização aguarda. Usá-lo? A monitorização passa a verificá-lo e o respetivo monitor do WatchFor é retomado.",
            }
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["sensor_back"] = {
    "title": "«{watch}»: {old} voltou ao Home Assistant",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Voltar a verificar {old}?",
                "description": "`{entity_id}` é exatamente o sensor que a monitorização aguarda, de volta ao Home Assistant. Voltar a verificá-lo? A monitorização passa a verificá-lo e o respetivo monitor do WatchFor é retomado.",
            }
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["z2m_availability"] = {
    "title": "O Zigbee2MQTT não avisa quando um sensor a bateria deixa de comunicar",
    "fix_flow": z2m_flow,
}
S["issues"]["z2m_restart"] = {
    "title": "O Zigbee2MQTT precisa de reiniciar para a disponibilidade ter efeito",
    "fix_flow": z2m_flow,
}


# ---- 0.6.0: one home, one channel (onboarding, battery levels, homes) ----
S["config"]["step"]["watched"] = {
    "title": "Quase pronto",
    "description": "{headline} O que é vigiado:\n{watched}\n\n{recipient}\n\n{result}\n\nTudo o que está abaixo é opcional; pode alterá-lo mais tarde no WatchFor.",
    "menu_options": {
        "test_alert": "Enviar-me um alerta de teste",
        "telegram": "Receber alertas no Telegram",
        "app": "Receber alertas na app WatchFor",
        "email": "Receber alertas por email",
        "finish": "Concluir a configuração",
    },
    "menu_option_descriptions": {
        "test_alert": "É enviado já, tal como um alerta verdadeiro.",
        "telegram": "Abre o bot do WatchFor: carregue em Iniciar e volte.",
        "app": "Alertas push no seu telemóvel.",
        "email": "Para o endereço de email da sua conta WatchFor.",
        "finish": "A casa aparece no WatchFor dentro de segundos.",
    },
}
S["config"]["step"]["app"] = {
    "title": "App WatchFor",
    "description": "1. Instale a app: [Google Play]({play_url}){qr}\n\nInicie sessão com a sua conta WatchFor e os alertas desta casa chegam como notificações push. Carregue em **Submeter** para voltar.",
}
S["config"]["progress"]["telegram"] = (
    "Abra [o bot do WatchFor no Telegram]({link}) no telemóvel ou no computador e carregue em **Iniciar**. Esta janela avança sozinha assim que o Telegram estiver ligado (até 5 minutos)."
)
S["config"]["create_entry"]["created_home_more"] = (
    "O WatchFor vigia agora **{home}** como uma só casa: uma ligação e um relatório para todas as verificações. [Abrir a casa no WatchFor]({home_url}).\n\nTambém foi criado:\n{created}\n\nOs alertas são enviados pelo próprio WatchFor, por isso chegam mesmo quando falha a eletricidade ou a internet em casa. [O que sai da sua casa]({privacy_url}).\n\nSe o Home Assistant lhe pedir agora para dar nomes a dispositivos e escolher divisões, pode simplesmente carregar em **Saltar e concluir**."
)
S["config"]["create_entry"]["created_home"] = (
    "O WatchFor vigia agora **{home}** como uma só casa: uma ligação e um relatório para todas as verificações. [Abrir a casa no WatchFor]({home_url}).\n\nOs alertas são enviados pelo próprio WatchFor, por isso chegam mesmo quando falha a eletricidade ou a internet em casa. [O que sai da sua casa]({privacy_url}).\n\nSe o Home Assistant lhe pedir agora para dar nomes a dispositivos e escolher divisões, pode simplesmente carregar em **Saltar e concluir**."
)
S["config"]["step"]["telegram"] = {"title": "Ligar o Telegram"}
S["options"]["step"]["advanced"]["data"]["battery_critical"] = (
    "Limite de bateria crítica"
)
S["options"]["step"]["advanced"]["data"]["battery_critical_safety"] = (
    "Limite crítico dos sensores de segurança"
)
S["options"]["step"]["advanced"]["data_description"]["battery_threshold"] = (
    "Uma bateria neste nível ou abaixo conta como fraca."
)
S["options"]["step"]["advanced"]["data_description"]["battery_critical"] = (
    "Uma bateria neste nível ou abaixo é crítica: o WatchFor avisa logo. Não pode ser superior ao limite de bateria fraca."
)
S["options"]["step"]["advanced"]["data_description"]["battery_critical_safety"] = (
    "O mesmo para as baterias dos sensores de fuga, fumo, gás e porta abrangidos por uma verificação de segurança: avisam mais cedo."
)
S["options"]["error"]["critical_above_low"] = (
    "Um limite crítico não pode ser superior ao limite de bateria fraca."
)
S["options"]["error"]["safety_below_critical"] = (
    "O limite dos sensores de segurança não pode ser inferior ao limite crítico."
)
S["options"]["step"]["advanced"]["description"] = "{home_note}"
S["options"]["step"]["gone"]["description"] += "\n\n{home_note}"
S["options"]["step"]["gone"]["data"]["new_safety_sensor"] = (
    "É emparelhado um novo sensor de fuga, fumo ou porta"
)
S["options"]["step"]["gone"]["data_description"]["new_safety_sensor"] = (
    "Juntá-lo sozinho à verificação de segurança do seu tipo, ou perguntar primeiro em Reparações."
)
S["selector"]["new_safety_sensor"] = {
    "options": {"auto": "Juntá-lo automaticamente", "ask": "Perguntar-me primeiro"}
}
S["config"]["step"]["privacy"] = {
    "title": "Nomes dos sensores no WatchFor?",
    "description": "O WatchFor tem de saber quando algo está mal. Não precisa de saber como se chamam os seus sensores. Escolha o que os relatórios para o WatchFor contêm ([o que sai da sua casa]({privacy_url})).\n\nNo modo privado, um alerta diz «Fuga de água · 1 sensor reports a problem», e abre o Home Assistant para ver qual. Pode alterar isto mais tarde em Configurar › Definições avançadas.",
    "menu_options": {
        "share_names": "Enviar os nomes dos sensores (alertas mais úteis)",
        "private_names": "Privado: os nomes ficam no Home Assistant",
    },
    "menu_option_descriptions": {
        "share_names": "Os alertas indicam o sensor, a divisão e o nível da bateria: «Fuga cozinha: molhado».",
        "private_names": "Só os problemas e os números saem da sua casa. As suas próprias verificações chamam-se «Watch 1», «Watch 2»…",
    },
}
S["options"]["step"]["advanced"]["data"]["private_mode"] = (
    "Modo privado: os nomes ficam no Home Assistant"
)
S["options"]["step"]["advanced"]["data_description"]["private_mode"] = (
    "Os relatórios enviam só problemas e números: nenhum nome de sensor, dispositivo ou divisão, nenhum ID de entidade, nenhuma percentagem de bateria, e as suas próprias verificações chamam-se «Watch 1», «Watch 2»… Um alerta diz então «Fuga de água · 1 sensor reports a problem», e abre o Home Assistant para ver qual."
)
S["issues"]["home_waiting_for_slot"] = {
    "title": "A sua casa WatchFor está à espera de um lugar livre",
    "description": "O plano WatchFor de {organization} não tem nenhum lugar livre para casas, por isso o WatchFor ainda não vigia esta casa como uma só casa. As verificações que já tinham o seu próprio monitor WatchFor mantêm-no até lá. Liberte um lugar ou mude de plano; o Home Assistant muda sozinho.",
}
S["issues"]["home_claim_blocked"] = {
    "title": "O WatchFor ainda não conseguiu agrupar as verificações desta casa",
    "description": "{reason}\n\nO WatchFor não mudou nada: cada monitorização mantém o seu próprio monitor do WatchFor e alerta como antes. Veja as suas casas no WatchFor ({url}); o Home Assistant tenta novamente de poucas em poucas horas.",
}
S["issues"]["home_unmerged"] = {
    "title": "Esta casa já não é uma só casa no WatchFor",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Voltar a agrupar as verificações numa só casa?",
                "description": "A casa de {organization} já não está no WatchFor: foi novamente dividida em monitores por monitorização, ou apagada. Se foi dividida, cada monitorização volta a comunicar com o seu próprio monitor do WatchFor. Se foi apagada, nada vigia esta casa de fora até voltar a agrupar as monitorizações. Submeta para voltar a fazer delas uma casa, ou ignore isto para deixar tudo como está.",
            }
        },
        "abort": {"failed": "Não foi possível: {error}"},
    },
}
S["config"]["step"]["package"]["description"] = "\n".join(
    "{plan_line}" if "{free_slots}" in _line else _line
    for _line in S["config"]["step"]["package"]["description"].split("\n")
)
S["config"]["step"]["package"]["data_description"]["device_health"] = (
    "Alerta quando há dispositivos que deixam de responder (indisponíveis durante 15 min) ou uma bateria está a 20 % ou menos."
)
S["config"]["step"]["package"]["data_description"]["suggestions"] = (
    "Monitorizações prontas para os sensores que encontrámos."
)
S["config"]["create_entry"]["created_waiting"] = (
    "Todas as casas do seu plano estão em uso, por isso, para já, cada monitorização tem o seu próprio monitor do WatchFor, como antes:\n{created}\n\nAssim que houver uma casa livre (remova uma em WatchFor › Casas ou mude para um plano maior), passam sozinhas a ser uma casa. Até lá, uma nota em Definições › Reparações lembra-o. [O que sai da sua casa]({privacy_url}).\n\nSe o Home Assistant pedir agora para dar nome a dispositivos e escolher áreas, pode simplesmente premir **Ignorar e concluir**."
)
S["config"]["create_entry"]["created_home_paused"] = (
    "**{home}** está no WatchFor, mas a casa está **em pausa** lá: não sai nenhum alerta até a retomar ([abrir a casa]({home_url})). Até lá, Definições › Reparações lembra-o.\n\n[O que sai da sua casa]({privacy_url}).\n\nSe o Home Assistant pedir agora para dar nome a dispositivos e escolher áreas, pode simplesmente premir **Ignorar e concluir**."
)
S["config"]["error"]["homes_busy"] = (
    "O WatchFor está ocupado neste momento (demasiados pedidos). Aguarde um momento e prima Enviar novamente: nada foi configurado duas vezes."
)
S["issues"]["home_paused"] = {
    "title": "A sua casa no WatchFor está em pausa",
    "description": "A casa de {organization} está em pausa no WatchFor, por isso não sai nenhum alerta para ela, nem mesmo se o Home Assistant ficar offline. O Home Assistant continua a enviar relatórios. Retome-a no WatchFor ([abrir a casa]({url})); o histórico e as definições mantêm-se.",
}
S["issues"]["home_too_many_checks"] = {
    "title": "Mais de 64 verificações para uma casa",
    "description": "Uma casa do WatchFor comunica no máximo {limit} verificações, e esta tem {count}. As primeiras {limit} entram no relatório da casa; as outras {left} mantêm o seu próprio monitor do WatchFor se o tinham e, caso contrário, não são vigiadas de fora. Remova algumas monitorizações em Configurar para que tudo caiba na casa.",
}
S["issues"]["new_safety_sensor"] = {
    "title": "Sensor novo {sensor}: vigiá-lo em «{watch}»?",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Vigiar {sensor}?",
                "description": "`{entity_id}` acabou de ser emparelhado e parece-se com os sensores da verificação de segurança «{watch}». Submeta para o juntar, ou ignore isto para o deixar de fora.",
            }
        },
        "abort": {
            "failed": "Não foi possível: {error}",
            "nothing_new": "Esse sensor ou essa verificação já não existe.",
        },
    },
}

# 0.6.7: Repairs notes when WatchFor's answer or address can't be used.
S["issues"]["metrics_unavailable"] = {
    "title": "Não é possível ler os números de disponibilidade do WatchFor",
    "description": (
        "O Home Assistant não conseguiu ler do WatchFor os números de disponibilidade, tempo de resposta e expiração de {organization}: {error}\n\nTudo o resto continua a funcionar, e esses números ficam como foram lidos da última vez. O Home Assistant tenta de novo a cada 5 minutos; este aviso desaparece quando funcionar."
    ),
}
S["issues"]["ping_refused"] = {
    "title": "O Home Assistant deixou de enviar sinais de vida ao WatchFor",
    "description": (
        "O WatchFor deu a {organization} um endereço de sinal de vida que não está no servidor WatchFor com que esta integração foi configurada ({server}), por isso o Home Assistant não enviou nada para lá. Até isto ser resolvido, o WatchFor não recebe sinal de vida nem relatório desta casa e pode alertar que está offline.\n\nSe {server} for o servidor certo, remova a integração WatchFor e adicione-a de novo, para que o WatchFor dê um endereço novo. Este aviso desaparece assim que sair um sinal de vida."
    ),
}
S["issues"]["screenshot_refused"] = {
    "title": "Uma captura de ecrã do WatchFor não foi carregada",
    "description": (
        "O WatchFor deu ao Home Assistant uma ligação para uma captura de ecrã de {monitor} que não está no armazenamento do WatchFor ({host}), por isso o Home Assistant não a abriu e continua a mostrar a última captura. Este aviso desaparece quando uma captura for carregada."
    ),
}
# 0.7: the sensors of the machine Home Assistant runs on.
S["entity"]["sensor"].update(
    {
        "host_cpu": {"name": "CPU"},
        "host_memory": {"name": "Memória"},
        "host_disk": {"name": "Disco"},
        "host_disk_free": {"name": "Espaço livre em disco"},
        "host_database": {"name": "Tamanho da base de dados"},
    }
)

# 0.7.0: one mode. Home Assistant connects to WatchFor only as a home: no
# monitor per watch, no claim, nothing deleted or re-created per watch.
S["config"]["step"]["api_key"]["description"] = (
    "Crie uma chave no WatchFor: [Settings → API keys]({keys_url}). {scopes}\n\nNão tem conta WatchFor? [Crie uma gratuitamente]({signup_url})."
)
S["config"]["step"]["access"] = {
    "title": "O que pode o Home Assistant alterar no WatchFor?",
    "description": "Pode alterar isto mais tarde em Configurar (volta a iniciar sessão).",
    "menu_options": {
        "access_write": "Leitura + escrita (recomendado)",
        "access_home_only": "Leitura + só esta casa",
        "access_read": "Só leitura",
    },
    "menu_option_descriptions": {
        "access_write": "Esta casa, os seus monitores, incidentes e manutenção: assumir e pausar a partir do Home Assistant.",
        "access_home_only": "Acesso mínimo: o Home Assistant altera só esta casa. Assuma incidentes e pause monitores no WatchFor.",
        "access_read": "Os seus monitores no Home Assistant, mas nenhuma casa no WatchFor: nada vigia esta casa a partir do exterior.",
    },
}
S["config"]["error"].pop("plan_limit")
for _key in ("created", "created_partial", "created_waiting"):
    S["config"]["create_entry"].pop(_key)
S["config"]["create_entry"]["created_no_home"] = (
    "O WatchFor Homes ainda não está disponível para a sua organização, por isso o WatchFor ainda não vigia esta casa a partir do exterior. As suas monitorizações são verificadas no Home Assistant, e uma nota em Definições › Reparações avisa quando isto mudar; o Home Assistant pergunta ao WatchFor uma vez por dia.\n\nTambém criado:\n{created}\n\n[Abrir o WatchFor]({dashboard_url}). [O que sai da sua casa]({privacy_url}).\n\nSe o Home Assistant pedir agora para dar nome aos dispositivos e escolher áreas, pode simplesmente premir **Saltar e terminar**."
)
S["config"]["create_entry"]["created_read_only"] = (
    "Os seus monitores do WatchFor estão agora no Home Assistant. Com uma ligação só de leitura, o WatchFor não vigia esta casa a partir do exterior.\n\n[Abrir o WatchFor]({dashboard_url}). [O que sai da sua casa]({privacy_url}).\n\nSe o Home Assistant pedir agora para dar nome aos dispositivos e escolher áreas, pode simplesmente premir **Saltar e terminar**."
)
S["config"]["step"]["reauth_confirm"]["description"] = (
    "A sessão do WatchFor para {organization} expirou. Inicie sessão novamente para manter os monitores atualizados no Home Assistant. (Entretanto, o Home Assistant continuou a enviar relatórios ao WatchFor.)"
)
S["options"]["step"]["watch_confirm"]["description"] = (
    "**{preview}**\n\nNeste momento, esta monitorização abrange {count}. Ao guardar, é adicionada às verificações desta casa no WatchFor."
)
S["options"]["step"]["watch_confirm_private"]["description"] = (
    "**{preview}**\n\nNeste momento, esta monitorização abrange {count}. Ao guardar, é adicionada às verificações desta casa no WatchFor.\n\n🔒 Esta monitorização inclui uma pessoa, um telemóvel ou um sensor de localização. O WatchFor só fica a saber que a regra se verificou — nunca onde alguém está."
)
S["options"]["step"]["presets"]["data"].pop("remove_mode")
S["options"]["step"]["presets"]["data_description"].pop("remove_mode")
for _key in ("silence_minutes",):
    S["options"]["step"]["advanced"]["data"].pop(_key)
    S["options"]["step"]["advanced"]["data_description"].pop(_key)
S["options"]["step"]["advanced"]["data_description"]["extra_tags"] = (
    "Adicionadas às verificações a partir do exterior que este Home Assistant cria, p. ex. para agrupar várias casas."
)
S["options"]["step"]["advanced"]["data_description"]["remove_mode"] = (
    "O que acontece a esta casa e às verificações a partir do exterior no WatchFor."
)
S["options"]["step"]["gone"]["description"] = (
    "Um sensor pode sair do Home Assistant: um dispositivo removido, uma integração substituída (ZHA → Zigbee2MQTT), uma entidade com novo nome. Um sensor que mudou de nome é seguido automaticamente; para os outros casos, escolha aqui.\n\nO relatório da casa indica os sensores que desapareceram até substituir o sensor, o remover da monitorização ou deixar a monitorização aguardar um sensor (a respetiva verificação fica então em pausa no WatchFor, com o histórico guardado). Com «Só notificação do Home Assistant», a monitorização passa logo a aguardar um sensor, e as Reparações perguntam o que fazer.\n\n{home_note}"
)
S["options"]["step"]["init"]["menu_options"]["access"] = "Acesso"
S["options"]["step"]["init"]["menu_option_descriptions"]["access"] = (
    "O que o Home Assistant pode alterar no WatchFor: leitura + escrita, só esta casa ou só leitura."
)
S["options"]["step"]["access"] = {
    "title": "Acesso",
    "description": "Agora: **{current}**. Para alterar, inicie sessão novamente no WatchFor e escolha lá o acesso. Submeta para começar.",
}
S["options"]["abort"]["reauth_started"] = (
    "O Home Assistant pede-lhe que volte a iniciar sessão no WatchFor: abra a notificação nas Definições."
)
S["options"]["error"].pop("plan_limit")
S["options"]["error"].pop("forbidden")
S["options"]["error"].pop("cannot_connect")
S["selector"]["watch_action"]["options"] = {
    "edit": "Editar",
    "fix_sensors": "Corrigir sensores em falta",
    "remove": "Remover",
}
S["selector"]["remove_mode"]["options"] = {
    "delete": "Eliminar a casa e as verificações que criou",
    "pause": "Pausar a casa (manter o histórico)",
    "keep": "Mantê-los em funcionamento",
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
    "Todos os sensores de «{watch}» saíram do Home Assistant, por isso a monitorização aguarda um sensor: nada é verificado, a respetiva verificação está em pausa no WatchFor e o histórico guardado."
)
_waiting["menu_options"] = {
    "pick": "Escolher um sensor…",
    "keep_waiting": "Continuar a aguardar (sem mais lembretes)",
    "remove": "Remover a monitorização",
}
_waiting["menu_option_descriptions"]["pick"] = (
    "A monitorização passa a verificá-lo; a respetiva verificação no WatchFor continua."
)
S["issues"]["new_sensor"]["fix_flow"]["step"]["init"]["description"] = (
    "`{entity_id}` parece ser o mesmo dispositivo que a monitorização aguarda. Usá-lo? A monitorização passa a verificá-lo e a respetiva verificação no WatchFor continua."
)
S["issues"]["sensor_back"]["fix_flow"]["step"]["init"]["description"] = (
    "`{entity_id}` é exatamente o sensor que a monitorização aguarda, de volta ao Home Assistant. Voltar a verificá-lo? A monitorização passa a verificá-lo e a respetiva verificação no WatchFor continua."
)
S["issues"]["home_waiting_for_slot"] = {
    "title": "A sua casa WatchFor está à espera de um lugar livre",
    "description": "O plano do WatchFor de {organization} não tem nenhum lugar livre para casas, por isso o WatchFor ainda não vigia esta casa. Liberte um lugar ou mude de plano; a casa começa sozinha.",
}
S["issues"]["home_unmerged"] = {
    "title": "Esta casa foi removida do WatchFor",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Adicionar novamente esta casa ao WatchFor?",
                "description": "A casa de {organization} foi removida do WatchFor, por isso nada a vigia a partir do exterior. Submeta para a adicionar novamente, ou ignore isto para a deixar de fora.",
            }
        },
        "abort": {"failed": "Não foi possível: {error}"},
    },
}
S["issues"]["home_too_many_checks"] = {
    "title": "Monitorizações não enviadas ao WatchFor: {count}",
    "description": "Uma casa do WatchFor tem no máximo {limit} verificações. Estas monitorizações ultrapassam o limite e não são enviadas ao WatchFor, por isso nada as vigia a partir do exterior: {watches}.\n\nRemova ou junte monitorizações em Configurar para as enviar.",
}
S["issues"]["homes_unavailable"] = {
    "title": "O WatchFor Homes ainda não está disponível para a sua organização",
    "description": "O WatchFor Homes ainda não está disponível para {organization}, por isso o WatchFor não vigia esta casa a partir do exterior. As suas monitorizações continuam a ser verificadas no Home Assistant, e os seus monitores continuam a funcionar.\n\nMantenha o WatchFor para Home Assistant 0.6.x até lá. O Home Assistant volta a perguntar ao WatchFor uma vez por dia; esta nota desaparece quando a casa estiver configurada.",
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
    "title": "O WatchFor Homes ainda não está disponível para a sua organização",
    "description": "O WatchFor Homes ainda não está disponível para {organization}, por isso o WatchFor não o vai alertar sobre estas verificações. Fique na 0.6.x até lá – a 0.7.0 para os monitores antigos por verificação, e eles iriam alertar.\n\nAs suas verificações continuam a ser feitas no Home Assistant e os seus monitores continuam a funcionar. O Home Assistant volta a perguntar ao WatchFor uma vez por dia; esta nota desaparece quando a casa estiver configurada.",
}
S["config"]["create_entry"]["created_no_home"] = (
    "O WatchFor Homes ainda não está disponível para a sua organização, por isso o WatchFor não o vai alertar sobre estas verificações. Fique na 0.6.x até lá – a 0.7.0 para os monitores antigos por verificação, e eles iriam alertar. Uma nota em Definições › Reparações avisa quando isto mudar.\n\nTambém criado:\n{created}\n\n[Abrir o WatchFor]({dashboard_url}). [O que sai da sua casa]({privacy_url}).\n\nSe o Home Assistant pedir agora para dar nome aos dispositivos e escolher divisões, pode simplesmente premir **Ignorar e terminar**."
)
S["issues"]["home_blocked"] = {
    "title": "Esta ligação ao WatchFor não pode adicionar esta casa",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Voltar a ligar ao WatchFor?",
                "description": "O WatchFor recusou adicionar a casa de {organization}: {reason}\n\nIsso acontece com o início de sessão de um membro que não é proprietário nem administrador, com uma chave só de leitura ou com uma chave «só esta casa» criada para outro Home Assistant. Confirme para voltar a iniciar sessão (ou colar uma chave nova) como proprietário ou administrador. O Home Assistant também volta a perguntar uma vez por dia.",
            }
        },
        "abort": {"failed": "Não foi possível: {error}"},
    },
}
S["config"]["error"]["home_refused"] = (
    "O WatchFor recusou adicionar esta casa: este início de sessão ou esta chave não pode adicionar casas (um membro que não é proprietário nem administrador, uma chave só de leitura ou uma chave «só esta casa» criada para outro Home Assistant). Inicie sessão como proprietário ou administrador, ou use uma chave nova."
)

# 0.7.0 QA: Homes availability told before the questions (a new install never
# hears about 0.6.x), a refusal at setup with WatchFor's reason and two ways
# on, a reconnect from Repairs that says why (never "expired").
S["config"]["step"]["homes_unavailable"] = {
    "title": "O WatchFor Homes ainda não está disponível",
    "description": "O WatchFor Homes ainda não está disponível para {organization} – as suas verificações continuam a funcionar no Home Assistant, mas o WatchFor não o pode alertar sobre elas.\n\nPode terminar a configuração agora: o Home Assistant pergunta ao WatchFor uma vez por dia e adiciona esta casa quando o Homes estiver disponível.",
}
S["config"]["step"]["home_refused"] = {
    "title": "O WatchFor não pode adicionar esta casa",
    "description": "O WatchFor recusou adicionar esta casa: {reason}\n\nIsto acontece com o início de sessão de um membro que não é proprietário nem administrador, uma chave só de leitura ou uma chave «só esta casa» criada para outro Home Assistant.",
    "menu_options": {
        "refused_finish": "Terminar sem casa (Definições › Reparações propõe voltar a ligar)",
        "refused_back": "Voltar e ligar como proprietário ou administrador",
    },
}
S["config"]["step"]["reauth_home"] = {
    "title": "Volte a ligar para o WatchFor poder adicionar esta casa",
    "description": "O WatchFor recusou adicionar a casa de {organization}: {reason}\n\nInicie sessão de novo como proprietário ou administrador da organização, ou cole uma chave de leitura + escrita. Entretanto, as suas verificações continuam a funcionar no Home Assistant.",
}
_tail = S["config"]["create_entry"]["created_no_home"].split("\n\n", 1)[1]
S["config"]["create_entry"]["created_no_home"] = (
    "O WatchFor Homes ainda não está disponível para a sua organização – as suas verificações continuam a funcionar no Home Assistant, mas o WatchFor não o pode alertar sobre elas. O Home Assistant pergunta ao WatchFor uma vez por dia e adiciona esta casa quando o Homes estiver disponível; entretanto, uma nota em Definições › Reparações indica-o."
    + "\n\n"
    + _tail
)
S["config"]["create_entry"]["created_home_blocked"] = (
    "Esta casa não está no WatchFor: o WatchFor recusou adicioná-la ({reason}). As suas verificações continuam a funcionar no Home Assistant, mas o WatchFor não o pode alertar sobre elas. Definições › Reparações propõe voltar a ligar como proprietário ou administrador; o Home Assistant também volta a perguntar uma vez por dia."
    + "\n\n"
    + _tail
)
S["config"]["error"].pop("home_refused")
S["issues"]["homes_unavailable_new"] = {
    "title": "O WatchFor Homes ainda não está disponível para a sua organização",
    "description": "O WatchFor Homes ainda não está disponível para {organization} – as suas verificações continuam a funcionar no Home Assistant, mas o WatchFor não o pode alertar sobre elas.\n\nO Home Assistant volta a perguntar ao WatchFor uma vez por dia; esta nota desaparece quando a casa estiver configurada.",
}
S["issues"]["home_blocked"]["fix_flow"]["abort"]["reconnect_started"] = (
    "Volte a ligar para o WatchFor poder adicionar esta casa: abra [o WatchFor em Definições › Dispositivos e serviços]({url}) e termine lá a ligação. Esta nota desaparece quando a casa for adicionada."
)

# QA batch 2: Repairs' own Ignore (in the note's menu) is named, never a
# button this dialog doesn't have.
S["issues"]["home_unmerged"]["fix_flow"]["step"]["init"]["description"] = (
    "A casa de {organization} foi removida do WatchFor, por isso nada a vigia do exterior. Submeta para a adicionar de novo. Para a deixar de fora, feche isto e escolha **Ignorar** no menu ⋮ desta nota, em Definições › Reparações."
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
    + "Cole uma chave de API de leitura + escrita de um proprietário ou administrador da organização. O Home Assistant volta a perguntar ao WatchFor de imediato.",
    "data": {"api_key": S["config"]["step"]["api_key"]["data"]["api_key"]},
}
_flow["error"] = {
    "invalid_auth": S["config"]["error"]["invalid_auth"],
    "cannot_connect": S["config"]["error"]["cannot_connect"],
    "wrong_organization": S["config"]["abort"]["wrong_organization"],
    "read_only": "Essa chave só pode ler. Crie uma chave de leitura + escrita como proprietário ou administrador.",
}
_flow["abort"].pop("reconnect_started")
_flow["abort"]["reconnect_reconfigure"] = (
    "Volte a ligar para o WatchFor poder adicionar esta casa: abra [o WatchFor em Definições › Dispositivos e serviços]({url}), escolha ⋮ › **Reconfigurar** e inicie sessão como proprietário ou administrador da organização."
)
S["config"]["step"].pop("reauth_home")

# 0.7.1: one set of checks for a watch (Configure and the dashboard's editor).
S["options"]["error"]["value_number"] = "Escreva um número, como 20 ou 4,5."
S["options"]["error"]["value_required"] = "Preencha este campo."
S["options"]["error"]["too_long"] = "É demasiado longo. Encurte-o."

# 0.7.3: WatchFor no longer adds a dashboard itself (HACS review). Setup says
# how to add it, in Home Assistant's own words for the buttons.
_DASHBOARD_TIP = "**O seu painel WatchFor:** abra [Configuração › Painéis](/config/lovelace/dashboards), carregue em **Adicionar painel**, escolha **WatchFor** e carregue em **Criar**. Cria-se sozinho a partir desta casa."
for _step in (S["config"]["step"]["package"], S["options"]["step"]["monitors"]):
    _step["data"].pop("sidebar_dashboard")
    _step["data_description"].pop("sidebar_dashboard")
S["options"]["step"]["init"]["menu_option_descriptions"]["monitors"] = (
    "Que monitores do WatchFor passam a ser dispositivos aqui."
)
_visible = S["options"]["step"]["monitors"]["data_description"]
assert "no painel da barra lateral" in _visible["monitors_visible_to"]
_visible["monitors_visible_to"] = _visible["monitors_visible_to"].replace(
    "no painel da barra lateral", "no painel do WatchFor"
)
for _key, _text in S["config"]["create_entry"].items():
    _head, _sep, _rest = _text.partition("\n\n")
    S["config"]["create_entry"][_key] = _head + "\n\n" + _DASHBOARD_TIP + _sep + _rest

if __name__ == "__main__":
    write_language("pt", S)
