"""Brazilian Portuguese strings (writes translations/pt-BR.json; keys must mirror English).

Home Assistant pt-BR wording followed (frontend 20261125.5 + core 2026.12.2):
  Settings = Configurações · Devices & services = Dispositivos e serviços ·
  Add integration = Adicionar integração · Configure = Configurar ·
  Reconfigure = Reconfigurar · Submit = Enviar · Skip and finish = Pular e concluir ·
  Repairs = Reparos · System › Backups = Sistema › Backups · Sidebar = Barra lateral ·
  dashboard = dashboard · Labels = Etiquetas · Floors = Andares · Attributes = Atributos ·
  Unavailable = Indisponível · Unknown = Desconhecido · Online/Offline kept ·
  Acknowledged = Reconhecido (alert) · Resolved = Resolvido · Maintenance = Manutenção ·
  Response time = Tempo de resposta · Last seen = Visto pela última vez ·
  Health score = Pontuação de saúde · Certificate expiry = Expiração do certificado ·
  Conversation agent = Agente de conversação · Uptime = Tempo de atividade (Uptime Kuma
  "Tempo de atividade (30 dias)") · For at least = Por pelo menos · a trigger fires = aciona
  (field hints shared by triggers and conditions start with "Quando …", since a condition never fires).
WatchFor words: monitor = monitor, watch = verificação, heartbeat = heartbeat,
incident = incidente, acknowledge = reconhecer, uptime % = tempo de atividade (owner, 2026-12-12),
host = servidor, tag = tag. Voice: "você", as Home Assistant pt-BR.
"""

from translation_tools import write_language

entry_fields = {
    "config_entry_id": {
        "name": "Organização do WatchFor",
        "description": "Necessário apenas quando o Home Assistant está conectado a mais de uma organização do WatchFor.",
    },
}
device_field = {
    "name": "Monitor",
    "description": "O monitor do WatchFor (dispositivo) em que a ação será executada.",
}
monitor_id_field = {
    "name": "ID do monitor",
    "description": "ID do monitor no WatchFor, se você não escolher um dispositivo.",
}
incident_field = {
    "name": "ID do incidente",
    "description": "O número do incidente. As automações o recebem do evento `watchfor_incident` (`trigger.event.data.incident_id`).",
}
status_states = {
    "up": "No ar",
    "degraded": "Degradado",
    "down": "Fora do ar",
    "paused": "Pausado",
    "unknown": "Desconhecido",
}
event_states = {
    "incident_opened": "Aberto",
    "incident_acknowledged": "Reconhecido",
    "incident_resolved": "Resolvido",
}
created_footer = (
    "Os alertas vão para onde vão suas notificações do WatchFor (e-mail, por padrão). "
    "No [painel do WatchFor]({dashboard_url}) você pode adicionar Slack, Telegram, Discord, "
    "ntfy ou outro dos 16 tipos de canal. [O que sai da sua casa]({privacy_url}).\n\n"
    "Se o Home Assistant agora pedir para você dar nome aos dispositivos e escolher áreas, "
    "basta clicar em **Pular e concluir**."
)
alive_description = "Alerta você de fora em poucos minutos se o Home Assistant, a energia ou a internet cair. Reinicializações planejadas nunca geram alerta."
system_health_description = "Alerta quando atualizações ficam pendentes por 2 semanas, há reparos em aberto ou uma integração não carrega."
ignore_orphaned_description = "Dispositivos de uma integração desabilitada, não carregada ou removida ficam “indisponíveis” para sempre: são restos, não dispositivos que se desconectaram."
mcp_section = {
    "advanced": {
        "name": "Avançado: todas as ferramentas do WatchFor",
        "data": {"prepare_mcp": "Preparar o login do WatchFor para o cliente MCP"},
        "data_description": {
            "prepare_mcp": "Conecta o servidor MCP do próprio WatchFor ({mcp_url}) por meio da integração Model Context Protocol do Home Assistant. **Atenção:** a IA do Home Assistant passa a ter todas as ferramentas do WatchFor com as permissões da sua conta, inclusive excluir monitores, regras de alerta e páginas de status. O Home Assistant não bloqueia essas ferramentas nem pede confirmação, e qualquer pessoa que fale com esse assistente, inclusive por voz, pode usá-las. O Home Assistant prepara o login; depois você adiciona essa integração e cola o endereço."
        },
    }
}
reason_attribute = {"reason": {"name": "Motivo"}}

S = {
    "config": {
        "flow_title": "WatchFor: {name}",
        "step": {
            "user": {
                "title": "Conectar o WatchFor",
                "description": "O WatchFor monitora sua casa de fora: se o Home Assistant, a energia ou a internet cair, você recebe um alerta mesmo assim. Ele também traz seus monitores do WatchFor para o Home Assistant.\n\nAinda não tem conta? Ao entrar, você pode criar uma gratuitamente.",
                "menu_options": {
                    "oauth": "Entrar com o WatchFor (ou criar uma conta gratuita)",
                    "api_key": "Usar uma chave de API",
                },
                "menu_option_descriptions": {
                    "oauth": "Recomendado. Abre o watchfor.io: você entra ou se cadastra, autoriza o acesso e volta direto para cá.",
                    "api_key": "Cole uma chave criada em WatchFor → Settings → API keys.",
                },
            },
            "auth": {
                "title": "Entrar no WatchFor",
                "description": "Uma janela do WatchFor será aberta. Entre — ou crie uma conta gratuita — e autorize o acesso do Home Assistant. Depois, você volta direto para cá.",
            },
            "api_key": {
                "title": "Cole sua chave de API",
                "description": "Crie uma chave no WatchFor: [Settings → API keys]({keys_url}). Escolha o escopo **Read + write** para que o Home Assistant possa criar os próprios monitores de heartbeat e reconhecer incidentes.\n\nNão tem conta no WatchFor? [Crie uma gratuitamente]({signup_url}).",
                "data": {"api_key": "Chave de API"},
                "data_description": {
                    "api_key": "Começa com wf_live_. Fica armazenada apenas no Home Assistant e não será exibida novamente."
                },
                "sections": {
                    "advanced": {
                        "name": "Avançado",
                        "data": {"server": "Servidor do WatchFor"},
                        "data_description": {
                            "server": "Mantenha o padrão (watchfor.io), a menos que você use outro servidor do WatchFor."
                        },
                    }
                },
            },
            "read_only": {
                "title": "Esta chave só permite leitura",
                "description": "Com uma chave somente leitura, você verá seus monitores do WatchFor no Home Assistant, mas o WatchFor não poderá monitorar esta casa (isso exige uma chave com o escopo **Read + write**), e ações como reconhecer incidentes não funcionarão.\n\nVocê pode [criar uma chave de gravação]({keys_url}) e trocá-la depois no menu ⋮ da integração → Reconfigurar. Continuar somente com leitura?",
            },
            "organization": {
                "title": "Qual organização?",
                "description": "Sua conta do WatchFor pertence a várias organizações. Escolha a que esta casa deve usar.",
                "data": {"organization": "Organização"},
            },
            "package": {
                "title": "O que o WatchFor deve monitorar?",
                "description": "Já está tudo marcado — basta clicar em **Enviar** e o monitoramento começa. Você pode mudar isso a qualquer momento em Configurar.\n\n**Sua casa vista da internet:** {outside}\n**Encontrado nesta casa:** {found}; {batteries}.\n**Plano:** {plan} — monitores em uso: {used} de {limit}; livres: {free_slots}. Cada verificação abaixo usa um monitor.\n\nSó sai da sua casa o que você escolher, e apenas como um motivo curto quando algo dá errado ([o que sai da sua casa]({privacy_url})).",
                "data": {
                    "alive": "Este Home Assistant está online",
                    "backups": "Backups",
                    "device_health": "Saúde dos dispositivos",
                    "system_health": "Saúde do sistema",
                    "zigbee": "Coordenador Zigbee",
                    "suggestions": "Monitorar estes também de fora",
                    "check_reachable": "Verificar se meu Home Assistant pode ser acessado pela internet",
                    "show_monitors": "Mostrar meus monitores e servidores do WatchFor no Home Assistant",
                    "sidebar_dashboard": "Mostrar o WatchFor na barra lateral",
                    "monitor_scope": "Quais monitores",
                },
                "data_description": {
                    "alive": alive_description,
                    "backups": "Alerta quando um backup automático falha ou quando se passam 3 dias sem nenhum backup bem-sucedido. Só vem marcado quando os backups automáticos estão configurados (Configurações › Sistema › Backups) — caso contrário, alertaria na hora.",
                    "device_health": "Alerta quando dispositivos se desconectam (indisponíveis por 15 min) ou uma bateria fica abaixo de 20%.",
                    "system_health": system_health_description,
                    "zigbee": "Um único alerta quando a bridge do Zigbee2MQTT ou o ZHA para por 2 minutos — em vez de um para cada dispositivo Zigbee.",
                    "suggestions": "Verificações prontas para os sensores que encontramos. Cada uma é um monitor do WatchFor.",
                    "check_reachable": "Envia seu endereço de internet uma vez aos servidores de monitoramento do WatchFor para testá-lo. Deixe desmarcado se preferir não fazer isso.",
                    "show_monitors": "Cada monitor vira um dispositivo com um sensor de problema, um evento de incidente, um interruptor de pausa e um botão Verificar agora.",
                    "sidebar_dashboard": "Adiciona um dashboard do WatchFor à barra lateral. Ele se monta sozinho; você pode editá-lo ou ocultá-lo como qualquer dashboard.",
                    "monitor_scope": "Sua organização tem {monitors} monitores. Para manter o Home Assistant rápido, mostre apenas os monitores com a tag home-assistant (os problemas de todos os monitores continuam aparecendo no cartão e nos sensores do WatchFor).",
                },
                "sections": {
                    "advanced": {
                        "name": "Avançado",
                        "data": {
                            "device_integrations": "A Saúde dos dispositivos monitora dispositivos de",
                            "ignore_orphaned": "Ignorar dispositivos de integrações que não estão em execução",
                            "extra_tags": "Tags extras",
                        },
                        "data_description": {
                            "device_integrations": "Desmarque as integrações que não importam para você, por exemplo uma que você está removendo.",
                            "ignore_orphaned": ignore_orphaned_description,
                            "extra_tags": "Adicionadas a todos os monitores criados aqui, por exemplo para agrupar várias casas.",
                        },
                    }
                },
            },
            "outside": {
                "title": "Sua casa vista da internet",
                "description": "{result}",
                "data": {
                    "outside_checks": "Verificar meu endereço de acesso remoto de fora"
                },
                "data_description": {
                    "outside_checks": "Um teste HTTPS a cada 5 minutos e um teste de validade do certificado a partir de {region}, a região de monitoramento mais próxima de você. Usa 2 monitores."
                },
            },
            "reauth_confirm": {
                "title": "Entrar no WatchFor novamente",
                "description": "O login do WatchFor para {organization} expirou. Entre novamente para manter os monitores atualizados no Home Assistant. (Enquanto isso, o Home Assistant continuou enviando seus heartbeats ao WatchFor.)",
            },
        },
        "progress": {
            "analyze": "Analisando seu plano, seus dispositivos e se o Home Assistant pode ser acessado pela internet… (alguns segundos)",
        },
        "error": {
            "invalid_server": "Use um endereço https:// (http simples só para um servidor neste computador).",
            "invalid_auth": "Essa chave não funciona. Verifique se você copiou a chave inteira e se ela não foi revogada.",
            "cannot_connect": "Não foi possível acessar o WatchFor. Verifique a conexão do Home Assistant com a internet e tente novamente.",
            "plan_limit": "Monitores necessários: {needed}; livres no seu plano: {free_slots}. Desmarque alguns itens ou faça upgrade do plano.",
            "unknown": "Ocorreu um erro inesperado. Tente novamente.",
        },
        "abort": {
            "already_configured": "Esta organização do WatchFor já está conectada.",
            "reauth_successful": "Você entrou novamente. Tudo voltou ao normal.",
            "reconfigure_successful": "Salvo.",
            "wrong_organization": "Essa chave ou conta pertence a outra organização do WatchFor. Use uma da organização que você conectou originalmente.",
            "oauth_unavailable": "O login com o WatchFor não está disponível no momento. Use uma chave de API.",
            "no_organization": "Sua conta do WatchFor ainda não tem uma organização. Conclua o cadastro em watchfor.io e adicione a integração novamente.",
            "cannot_connect": "Não foi possível acessar o WatchFor. Tente novamente em um minuto.",
            "user_rejected_authorize": "Você não autorizou o acesso no WatchFor. Tente novamente ou use uma chave de API.",
            "oauth_error": "O login com o WatchFor não funcionou. Tente novamente ou use uma chave de API.",
            "oauth_failed": "O login com o WatchFor não funcionou. Tente novamente ou use uma chave de API.",
            "oauth_unauthorized": "O WatchFor não aceitou o login. Tente novamente ou use uma chave de API.",
            "oauth_timeout": "O WatchFor demorou demais para responder. Tente novamente ou use uma chave de API.",
            "authorize_url_timeout": "O WatchFor demorou demais para responder. Tente novamente ou use uma chave de API.",
            "no_url_available": "O Home Assistant não conhece o próprio endereço, então o login não consegue voltar para cá. Use uma chave de API.",
            "missing_configuration": "O login com o WatchFor não está configurado. Use uma chave de API.",
            "missing_credentials": "O login com o WatchFor não está configurado. Use uma chave de API.",
            "oauth_implementation_unavailable": "O login com o WatchFor não está disponível no momento. Use uma chave de API.",
        },
        "create_entry": {
            "created": "O WatchFor agora está monitorando sua casa. Criado no WatchFor:\n{created}\n\n"
            + created_footer,
            "created_partial": "O WatchFor agora está monitorando sua casa. Criado no WatchFor:\n{created}\n\nNão criado:\n{failed}\n\n"
            + created_footer,
            "default": "O WatchFor está conectado.",
        },
    },
    "options": {
        "step": {
            "init": {
                "title": "WatchFor",
                "menu_options": {
                    "add_watch": "Adicionar uma verificação",
                    "manage_watches": "Editar ou remover verificações",
                    "sensor_groups": "Grupos de sensores: avaliados pelo WatchFor",
                    "presets": "Verificações integradas (online, backups, dispositivos, sistema, Zigbee)",
                    "devices": "Saúde dos dispositivos e Zigbee",
                    "monitors": "Monitores exibidos no Home Assistant",
                    "ai": "Conectar assistentes de IA",
                    "advanced": "Configurações avançadas",
                },
                "menu_option_descriptions": {
                    "add_watch": "Alerta de fora quando algo na sua casa dá errado — um vazamento, uma porta que ficou aberta, um freezer quente demais.",
                    "manage_watches": "Alterar a regra de uma verificação ou removê-la.",
                    "sensor_groups": "As verificações que o WatchFor avalia pelos valores dos seus sensores e quais sensores o Home Assistant envia.",
                    "presets": "Ativar ou desativar as verificações prontas.",
                    "devices": "Quais integrações a Saúde dos dispositivos monitora, restos a ignorar, coordenadores Zigbee.",
                    "monitors": "Quais monitores do WatchFor viram dispositivos aqui, e o dashboard da barra lateral.",
                    "ai": "Pergunte a um assistente de IA “O que está fora do ar?” ou deixe que ele reconheça incidentes.",
                    "advanced": "Tempos, limites, dispositivos ignorados e o que acontece na remoção.",
                },
            },
            "add_watch": {
                "title": "Adicionar uma verificação",
                "description": "Escolha qualquer coisa da sua casa — entidades, dispositivos, áreas, andares ou etiquetas — e diga ao WatchFor quando alertar. O WatchFor alerta de fora, então funciona mesmo quando seu celular não consegue acessar a casa. Pessoas, celulares e sensores de localização só entram quando você os escolhe um por um.",
                "data": {
                    "name": "Nome",
                    "target": "O que monitorar",
                    "integration": "Apenas entidades desta integração",
                    "condition": "Alertar quando",
                },
                "data_description": {
                    "name": "Aparece nos alertas, por exemplo “Freezer quente demais”.",
                    "target": "Áreas, andares, etiquetas e dispositivos incluem suas entidades — inclusive as que você adicionar depois.",
                    "integration": "Opcional, por exemplo mqtt para dispositivos do Zigbee2MQTT.",
                    "condition": "O que conta como problema.",
                },
            },
            "watch_details": {
                "title": "Configurações da condição",
                # QA 0.7.1: how urgent is set in WatchFor per group (describe.py).
                "description": "{urgency}",
                "data": {
                    "below_value": "Abaixo de",
                    "above_value": "Acima de",
                    "state": "Estado",
                    "value": "Valor",
                    "attribute": "Atributo",
                    "for_minutes": "Duração mínima",
                    "stale_hours": "Sem dados por mais de",
                    "stale_basis": "Contar como sinal de vida",
                },
                "data_description": {
                    "below_value": "Um número na unidade da própria entidade, por exemplo 20 para 20%.",
                    "above_value": "Um número na unidade da própria entidade, por exemplo -12 para um freezer.",
                    "state": "Escolha o estado como a entidade o exibe — para uma porta, Aberto ou Fechado.",
                    "value": "O valor do atributo que gera o alerta.",
                    "attribute": "Como aparece em Atributos, nos detalhes da entidade.",
                    "for_minutes": "Ignora oscilações curtas: só alerta quando dura esse tempo.",
                    "stale_basis": "O que conta como sinal de que a entidade continua ativa.",
                },
            },
            "watch_schedule": {
                "title": "Precisa acontecer até",
                # QA 0.7.1: how urgent is set in WatchFor per group (describe.py).
                "description": "{urgency}",
                "data": {
                    "deadline": "Prazo (todos os dias)",
                    "trigger": "O que precisa acontecer",
                    "for_minutes": "Tolerância após o prazo",
                },
                "data_description": {
                    "deadline": "No fuso horário do Home Assistant.",
                    "trigger": "Uma das automações escolhidas é executada, o que você escolheu muda de estado ou um evento personalizado é disparado.",
                    "for_minutes": "Se ainda não tiver acontecido, o WatchFor alerta esse número de minutos após o prazo.",
                },
            },
            "watch_event": {
                "title": "Qual evento?",
                "data": {"event_type": "Tipo de evento"},
                "data_description": {
                    "event_type": "O event_type que sua automação ou script dispara, por exemplo backup_finished."
                },
            },
            "watch_state_to": {
                "title": "Qual estado?",
                "data": {"state": "Estado que precisa ser atingido"},
                "data_description": {
                    "state": "Deixe vazio se qualquer mudança contar."
                },
            },
            "watch_confirm": {
                "title": "Está tudo certo?",
                "description": "**{preview}**\n\nEntidades abrangidas agora: {count}. Ao salvar, um monitor é criado no WatchFor.",
            },
            "watch_confirm_private": {
                "title": "Está tudo certo?",
                "description": "**{preview}**\n\nEntidades abrangidas agora: {count}. Ao salvar, um monitor é criado no WatchFor.\n\n🔒 Esta verificação inclui uma pessoa, um celular ou um sensor de localização. O WatchFor só fica sabendo que a regra foi atendida — nunca onde alguém está.",
            },
            "sensor_groups": {
                "title": "Grupos de sensores: avaliados pelo WatchFor",
                "description": "O WatchFor avalia estas verificações com os grupos de sensores configurados no WatchFor (vazamento de água, fumaça, baterias, dispositivos offline…). O Home Assistant envia os valores dos sensores listados — a cada poucos minutos, e as mudanças de vazamento, fumaça, gás e CO na hora — e não avalia mais essas verificações por conta própria. Cada nome abre as regras dessa verificação no WatchFor.\n\n{watches}\n\nEnviado de cada sensor: nome, ID de entidade (a menos que desativado nas configurações avançadas), área, tipo, valor ou estado, unidade e quando mudou. Sensores de movimento, ocupação, presença e outros sem um valor que valha enviar: só se estão online. Nunca enviado: atributos, pessoas, celulares, lugares. [O que sai da sua casa]({privacy_url})",
            },
            "manage_watches": {
                "title": "Editar ou remover uma verificação",
                "data": {"watch": "Verificação", "action": "O que fazer"},
            },
            "presets": {
                "title": "Verificações integradas",
                "data": {
                    "alive": "Este Home Assistant está online",
                    "backups": "Backups",
                    "device_health": "Saúde dos dispositivos",
                    "system_health": "Saúde do sistema",
                    "zigbee": "Coordenador Zigbee",
                    "remove_mode": "Ao desativar uma verificação",
                },
                "data_description": {
                    "alive": alive_description,
                    "backups": "Alerta quando um backup automático falha ou quando se passam 3 dias sem nenhum backup bem-sucedido. Requer backups automáticos (Configurações › Sistema › Backups).",
                    "device_health": "Alerta quando dispositivos se desconectam ou uma bateria fica fraca (limites em Configurações avançadas).",
                    "system_health": system_health_description,
                    "zigbee": "Um único alerta quando a bridge do Zigbee2MQTT ou o ZHA para por 2 minutos; assim, a Saúde dos dispositivos não lista cada dispositivo Zigbee.",
                    "remove_mode": "O que acontece com o monitor do WatchFor de uma verificação que você desativar.",
                },
            },
            "devices": {
                "title": "Saúde dos dispositivos e Zigbee",
                "description": "A Saúde dos dispositivos informa duas coisas: **dispositivos que ficam offline** (continuam indisponíveis) e **baterias fracas**. Escolha as integrações para cada uma — os números mostram quantos dispositivos cada integração tem aqui. Em instalações novas, celulares (Mobile App) ficam fora da verificação de baterias: é normal a bateria de um celular ficar fraca. Integrações desabilitadas ou removidas são ignoradas automaticamente.",
                "data": {
                    "scope_quick": "Escolha rápida",
                    "battery_integrations": "Baterias fracas: verificar baterias de",
                    "device_integrations": "Dispositivos offline: monitorar dispositivos de",
                    "ignore_orphaned": "Ignorar dispositivos de integrações que não estão em execução",
                    "ignore_media_devices": "Não considerar TVs, alto-falantes e consoles offline",
                    "coordinators": "Coordenadores Zigbee a monitorar",
                },
                "data_description": {
                    "scope_quick": "“Manter as listas abaixo” usa o que você marcou; as outras opções substituem as duas listas quando você clica em Enviar.",
                    "battery_integrations": "Só contam as integrações também marcadas acima. Integrações adicionadas depois também são verificadas.",
                    "device_integrations": "Integrações adicionadas depois também são monitoradas.",
                    "ignore_orphaned": ignore_orphaned_description,
                    "ignore_media_devices": "Costumam ficar desligados. Continuam aparecendo nos detalhes da Saúde dos dispositivos como “não contado”.",
                    "coordinators": "Usado pela verificação Coordenador Zigbee (Verificações integradas). Um ZHA que nunca iniciou desde que o Home Assistant foi iniciado não é contado — a Saúde do sistema informa isso.",
                },
            },
            "monitors": {
                "title": "Monitores exibidos no Home Assistant",
                "description": "Mostrar menos monitores mantém o Home Assistant rápido. Os problemas de todos os monitores continuam chegando ao cartão do WatchFor e aos sensores da organização.",
                "data": {
                    "monitor_scope": "Mostrar",
                    "monitor_tags": "Tags",
                    "show_hosts": "Mostrar servidores (hosts)",
                    "sidebar_dashboard": "Mostrar o WatchFor na barra lateral",
                    "monitors_visible_to": "Quem vê monitores e incidentes",
                },
                "data_description": {
                    "monitor_tags": "Usadas quando só monitores com tags são exibidos.",
                    "sidebar_dashboard": "O dashboard do WatchFor que esta integração adicionou. Desativar remove esse dashboard; dashboards que você mesmo criou nunca são alterados.",
                    "monitors_visible_to": "Somente administradores: os outros usuários do Home Assistant e os assistentes de voz veem só a saúde da sua casa (as verificações e seus estados) no cartão do WatchFor, no painel da barra lateral e no Assist, e o registro e os eventos de incidentes não citam nenhum monitor. O Home Assistant não consegue esconder entidades de alguns usuários, então os dispositivos do WatchFor continuam visíveis para todos: cada monitor e servidor exibido aqui, e a organização com nome, contagens, eventos de incidentes e calendário de manutenção. “Nenhum” acima tira os monitores e os servidores.",
                },
            },
            "ai": {
                "title": "Conectar assistentes de IA",
                "description": "**Já funciona:** seu assistente de IA ({agents}) pode ler o WatchFor — pergunte “O que está fora do ar?” ou “Meu site está no ar?”. Para que ele possa reconhecer incidentes, iniciar manutenções ou criar verificações, ative **O Assist pode fazer alterações** nas configurações avançadas. Mesmo assim, só administradores do Home Assistant podem fazer isso, e o assistente pergunta antes.",
                "sections": mcp_section,
            },
            "ai_no_agent": {
                "title": "Conectar assistentes de IA",
                "description": "Ainda não há um agente de conversação com IA. Adicione um (OpenAI, Google Gemini, Anthropic, Ollama…) em Configurações › Dispositivos e serviços, permita que ele controle o Home Assistant e depois pergunte “O que está fora do ar?”. O Assist integrado do Home Assistant sem IA não entende essas perguntas.",
                "sections": mcp_section,
            },
            "advanced": {
                "title": "Configurações avançadas",
                "data": {
                    "assist_actions": "O Assist pode fazer alterações",
                    "voice_acknowledge": "Permitir reconhecer incidentes por voz",
                    "report_ok_items": "Incluir sensores sem problemas nos relatórios",
                    "send_entity_ids": "Enviar os IDs de entidade com os valores dos sensores",
                    "poll_interval": "Consultar o WatchFor a cada",
                    "silence_minutes": "Alertar quando o Home Assistant ficar em silêncio por",
                    "restart_grace_minutes": "Uma reinicialização planejada pode levar até",
                    "unavailable_minutes": "Um dispositivo é considerado desconectado após",
                    "include_unknown": "Considerar “desconhecido” também como desconectado",
                    "battery_threshold": "Limite de bateria fraca",
                    "exclude_entities": "Ignorar estas entidades",
                    "exclude_devices": "Ignorar estes dispositivos",
                    "update_days": "Atualizações podem esperar",
                    "backup_max_age_hours": "Alertar quando o último backup tiver mais de",
                    "extra_tags": "Tags extras nos monitores criados aqui",
                    "remove_mode": "Quando esta integração for removida",
                },
                "data_description": {
                    "assist_actions": "Permite que um assistente de IA reconheça incidentes, inicie manutenções e crie verificações quando um administrador do Home Assistant pedir. Ele pergunta antes de agir, mas um texto do WatchFor pode enganá-lo, então ative só se precisar. Desligado: ele só pode ler o WatchFor.",
                    "voice_acknowledge": "Assistentes de voz não sabem quem está falando, então, por padrão, só podem ler o WatchFor. Ative para permitir que também reconheçam incidentes — nada além disso.",
                    "report_ok_items": "Cada relatório enviado ao WatchFor lista os sensores monitorados com problema; com esta opção ativada, lista também os que estão bem (nome, área, estado), até 10 KB. Desativada: apenas problemas e contagens.",
                    "send_entity_ids": "Somente para as verificações que o WatchFor avalia (grupos de sensores): os relatórios incluem o ID de entidade de cada sensor (ex.: binary_sensor.kitchen_leak), o que ajuda o suporte. Desativado: apenas uma chave que não pode ser rastreada (os nomes continuam sendo enviados).",
                    "poll_interval": "Com que frequência o Home Assistant pede novidades ao WatchFor (a cada 60 s ≈ 1–2 requisições por minuto).",
                    "silence_minutes": "A verificação “Home Assistant online” alerta quando o WatchFor não recebe nada por esse tempo. Com estas configurações e o seu plano, o WatchFor alerta após cerca de {alive_detect} min sem contato.",
                    "restart_grace_minutes": "A espera mais longa após uma reinicialização. Uma reinicialização planejada abre uma janela de manutenção com essa duração, para não gerar alerta; ela termina assim que o Home Assistant volta. As verificações avaliam assim que todos os dispositivos que estavam online voltam, no máximo após esse tempo.",
                    "unavailable_minutes": "A Saúde dos dispositivos considera um dispositivo desconectado quando ele fica indisponível por esse tempo.",
                    "include_unknown": "Algumas integrações mostram “desconhecido” em vez de “indisponível” quando um dispositivo some.",
                    "battery_threshold": "A Saúde dos dispositivos alerta quando uma bateria fica abaixo deste valor.",
                    "exclude_entities": "Nunca contadas pela Saúde dos dispositivos nem pela Saúde do sistema.",
                    "exclude_devices": "Nunca contados pela Saúde dos dispositivos — por exemplo, um dispositivo que você desligou da tomada de propósito.",
                    "update_days": "A Saúde do sistema alerta quando uma atualização espera mais do que isso.",
                    "backup_max_age_hours": "A verificação Backups alerta quando o último backup automático bem-sucedido for mais antigo que isso.",
                    "extra_tags": "Adicionadas a todos os monitores do WatchFor que este Home Assistant criar, por exemplo para agrupar várias casas.",
                    "remove_mode": "O que acontece com os monitores do WatchFor que este Home Assistant criou.",
                },
            },
        },
        "error": {
            "attribute_private": "Atributos de localização (latitude, endereço, …) não podem ser monitorados — eles sairiam da sua casa.",
            "target_required": "Escolha pelo menos uma entidade, dispositivo, área, andar, etiqueta ou integração.",
            "plan_limit": "Seu plano do WatchFor não tem mais monitores livres. Remova uma verificação ou faça upgrade do plano.",
            "forbidden": "O WatchFor recusou: esta chave ou conta não pode criar monitores (requer acesso de gravação).",
            "cannot_connect": "Não foi possível acessar o WatchFor. Tente novamente.",
        },
        "abort": {
            "ai_done": "Nada foi alterado. As ferramentas do WatchFor continuam disponíveis para seu assistente de IA.",
            "mcp_ready": "Pronto. Agora adicione a integração Model Context Protocol (Configurações › Dispositivos e serviços › Adicionar integração, ou [este link]({start_url})), cole {mcp_url}, escolha **WatchFor** quando as credenciais forem solicitadas e autorize o acesso. Depois, habilite-a nas configurações do seu agente de conversação.",
            "mcp_failed": "Não foi possível preparar o login: {error}",
            "not_loaded": "O WatchFor não está em execução no momento (verifique a conexão), então as verificações não podem ser alteradas.",
        },
    },
    "selector": {
        "device_scope_quick": {
            "options": {
                "keep": "Manter as listas abaixo",
                "only_mqtt": "Apenas MQTT (Zigbee2MQTT)",
                "none": "Nenhuma (sem dispositivos offline, sem baterias)",
                "all": "Todas as integrações",
            }
        },
        "monitors_visible_to": {
            "options": {
                "everyone": "Todos",
                "admins": "Somente administradores",
            }
        },
        "monitor_scope": {
            "options": {
                "all": "Todos os monitores",
                "tags": "Apenas monitores com estas tags",
                "none": "Nenhum",
            }
        },
        "condition": {
            "options": {
                "below": "um número cair abaixo de…",
                "above": "um número passar de…",
                "state_is": "o estado for…",
                "state_not": "o estado não for…",
                "unavailable": "ficar indisponível ou desconhecido",
                "stale": "parar de enviar dados",
                "attribute_is": "um atributo for igual a…",
                "happens_by": "algo não acontecer até um horário, todos os dias",
            }
        },
        "stale_basis": {
            "options": {
                "last_reported": "Qualquer envio de dados (mesmo que o valor se repita)",
                "last_updated": "Qualquer atualização",
                "last_changed": "Uma mudança de valor",
            }
        },
        "trigger": {
            "options": {
                "state": "O que eu escolhi muda de estado",
                "automation": "Uma das automações escolhidas é executada",
                "event": "Um evento personalizado é disparado",
            }
        },
        "watch_action": {
            "options": {
                "edit": "Editar",
                "remove_delete": "Remover e excluir o monitor do WatchFor correspondente",
                "remove_pause": "Remover e pausar o monitor do WatchFor correspondente (mantém o histórico)",
                "remove_keep": "Remover, mas manter o monitor do WatchFor",
            }
        },
        "remove_mode": {
            "options": {
                "delete": "Excluir os monitores criados",
                "pause": "Pausá-los (mantém o histórico)",
                "keep": "Mantê-los em funcionamento",
            }
        },
    },
    "entity": {
        "binary_sensor": {
            "monitor_problem": {
                "name": "Status",
                "state_attributes": {
                    "status": {"name": "Status do WatchFor", "state": status_states},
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
                    "locations": {"name": "Locais com falha"},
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
                        "name": "Status do WatchFor",
                        "state": {
                            "online": "Online",
                            "stale": "Atrasado",
                            "offline": "Offline",
                            "never": "Nunca enviou dados",
                        },
                    }
                },
            },
            "organization_problem": {"name": "Status geral"},
            "watch": {"state_attributes": reason_attribute},
            "watch_alive": {
                "name": "Home Assistant online",
                "state_attributes": reason_attribute,
            },
            "watch_backups": {"name": "Backups", "state_attributes": reason_attribute},
            "watch_device_health": {
                "name": "Saúde dos dispositivos",
                "state_attributes": reason_attribute,
            },
            "watch_system_health": {
                "name": "Saúde do sistema",
                "state_attributes": reason_attribute,
            },
            "watch_zigbee": {
                "name": "Coordenador Zigbee",
                "state_attributes": reason_attribute,
            },
        },
        "sensor": {
            "open_incidents": {
                "name": "Incidentes abertos",
                "unit_of_measurement": "incidentes",
            },
            "monitors_down": {
                "name": "Monitores fora do ar",
                "unit_of_measurement": "monitores",
            },
            "monitors_degraded": {
                "name": "Monitores degradados",
                "unit_of_measurement": "monitores",
            },
            "monitors_total": {"name": "Monitores"},
            "health_score": {"name": "Pontuação de saúde"},
            "monitor_status": {"name": "Status do WatchFor", "state": status_states},
            "response_time": {"name": "Tempo de resposta"},
            "uptime_30d": {"name": "Tempo de atividade (30 dias)"},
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
        "switch": {"monitoring": {"name": "Monitoramento"}},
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
        "image": {"screenshot": {"name": "Última captura de tela"}},
        "calendar": {"maintenance": {"name": "Manutenção"}},
    },
    "device_automation": {
        "trigger_type": {
            "went_down": "Saiu do ar",
            "recovered": "Voltou ao ar",
            "certificate_expires": "Certificado expira dentro do número de dias informado",
            "domain_expires": "Domínio expira dentro do número de dias informado",
            "incident_opened": "Incidente aberto",
            "incident_acknowledged": "Incidente reconhecido",
            "incident_resolved": "Incidente resolvido",
            "went_offline": "Servidor ficou offline",
            "came_online": "Servidor voltou a ficar online",
            "disk_above": "Uso do disco passou da porcentagem informada",
            "watch_problem": "{entity_name} informou um problema",
            "watch_ok": "{entity_name} voltou a ficar OK",
        },
        "condition_type": {
            "is_down": "Está fora do ar",
            "is_up": "Está no ar",
            "certificate_within": "Certificado expira dentro do número de dias informado",
            "domain_within": "Domínio expira dentro do número de dias informado",
            "has_open_incident": "Tem um incidente aberto",
            "is_offline": "Servidor está offline",
            "is_online": "Servidor está online",
            "disk_above": "Uso do disco está acima da porcentagem informada",
            "watch_is_problem": "{entity_name} informa um problema",
            "watch_is_ok": "{entity_name} está OK",
        },
        "action_type": {
            "check_now": "Verificar agora",
            "pause": "Pausar monitoramento",
            "resume": "Retomar monitoramento",
            "acknowledge": "Reconhecer o incidente aberto",
            "start_maintenance": "Iniciar manutenção",
        },
        "extra_fields": {
            "days": "Dias",
            "percent": "Porcentagem",
            "duration": "Duração",
            "for": "Por pelo menos",
        },
        "extra_fields_descriptions": {
            "days": "Quando faltar esse número de dias ou menos (14 = duas semanas ou menos).",
            "percent": "Quando o uso do disco do servidor estiver acima desse valor.",
            "duration": "Quanto tempo dura a janela de manutenção, em minutos. Os alertas ficam suspensos durante esse período.",
            "for": "Aciona só depois que o estado se mantiver por esse tempo.",
        },
    },
    "exceptions": {
        "automation_device_missing": {
            "message": "O dispositivo {device_id} do WatchFor não existe mais ou ainda não foi carregado."
        },
        "automation_entity_missing": {
            "message": "O dispositivo {device_id} do WatchFor não tem uma entidade {key} habilitada; habilite-a nas entidades do dispositivo."
        },
        "admin_required": {
            "message": "Apenas um administrador do Home Assistant pode alterar monitores do WatchFor."
        },
        "auth_failed": {"message": "O WatchFor rejeitou a chave ou o login expirou."},
        "organization_gone": {
            "message": "Sua conta do WatchFor não tem mais acesso a esta organização."
        },
        "rate_limited": {
            "message": "O WatchFor pediu ao Home Assistant para diminuir o ritmo; ele tentará de novo mais tarde."
        },
        "update_failed": {
            "message": "Não foi possível ler os dados do WatchFor: {error}"
        },
        "cannot_connect": {"message": "Não foi possível acessar o WatchFor: {error}"},
        "action_failed": {"message": "O WatchFor não conseguiu fazer isso: {error}"},
        "forbidden": {
            "message": "Não permitido pelo WatchFor (a chave precisa de acesso de gravação ou o plano atingiu o limite): {error}"
        },
        "conflict": {"message": "Não é possível no momento: {error}"},
        "entry_not_found": {
            "message": "Essa organização do WatchFor não está configurada no Home Assistant."
        },
        "entry_not_loaded": {"message": "O WatchFor não está conectado no momento."},
        "entry_ambiguous": {
            "message": "Há mais de uma organização do WatchFor conectada; escolha uma."
        },
        "not_a_monitor": {
            "message": "O dispositivo {device_id} não é um monitor do WatchFor."
        },
        "monitor_required": {
            "message": "Escolha um monitor (dispositivo) ou informe um ID de monitor."
        },
        "incident_required": {
            "message": "Informe um ID de incidente ou escolha o monitor do incidente em questão."
        },
        "no_open_incident": {"message": "Esse monitor não tem incidente aberto."},
    },
    "issues": {
        "too_many_monitors": {
            "title": "Mostrando {limit} de {total} monitores do WatchFor",
            "description": "{organization} tem {total} monitores; o Home Assistant mostra os primeiros {limit} para continuar leve. Escolha menos em WatchFor → Configurar → Monitores exibidos no Home Assistant (por exemplo, apenas monitores com a tag home-assistant).",
        },
        "plan_limit": {
            "title": "O plano do WatchFor atingiu o limite",
            "description": "O WatchFor não conseguiu criar um monitor para {organization}: {error}\n\nRemova uma verificação em Configurar ou faça upgrade do plano do WatchFor; o Home Assistant tenta de novo na próxima reinicialização ou recarga.",
        },
        "watch_entities_missing": {
            "title": "“{watch}” verifica entidades que não existem mais",
            "description": "A verificação “{watch}” indica {count} entidades que o Home Assistant não tem mais: {entities}. Elas foram removidas ou renomeadas, então nada as verifica. A verificação continua avaliando as entidades restantes; se não sobrar nenhuma, informa um problema ao WatchFor.\n\nAbra *Configurações › Dispositivos e serviços › WatchFor › Configurar › Editar ou remover verificações* e escolha as entidades de novo.",
        },
        "heartbeat_failed": {
            "title": "Não foi possível criar o monitor do WatchFor",
            "description": "A criação de um monitor para {organization} falhou: {error}\n\nRecarregue a integração para tentar novamente.",
        },
        "heartbeat_missing": {
            "title": "O monitor do WatchFor de “{watch}” foi excluído",
            "fix_flow": {
                "step": {
                    "confirm": {
                        "title": "Criar novamente?",
                        "description": "O monitor do WatchFor por trás de “{watch}” não existe mais, então esta verificação não consegue alertar. Criar um novo?",
                    }
                },
                "abort": {
                    "failed": "Não foi possível criá-lo: {error}",
                    "reports_through_home": "Nada a fazer: “{watch}” agora informa pela casa no WatchFor, então o monitor antigo não é mais necessário.",
                },
            },
        },
        "entry_down": {
            "title": "{name} não inicia: {devices} sem conexão",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} não inicia",
                        "description": "{name} não inicia {since}, então {counted}. Se você removeu este dispositivo, exclua a entrada dele em **Configurações › Dispositivos e serviços** ([abrir {integration}]({entry_url})) e o alerta fecha. Se ele deveria estar funcionando, verifique a energia e a conexão.\n\nOu pare de monitorá-lo aqui: só os dispositivos dele ficam de fora (dá para desfazer em Configurar › Configurações avançadas › Ignorar estes dispositivos).",
                        "menu_options": {
                            "stop_watching": "Parar de monitorar {name}",
                        },
                    }
                },
                "abort": {"failed": "Não foi possível alterar: {error}"},
            },
        },
        "matter_down": {
            "title": "{name} offline: {devices} sem conexão",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} offline",
                        "description": "{name} não alcança o Matter Server {since}, então {counted}. Verifique se o app Matter Server (Configurações › Aplicativos) ou o seu próprio servidor Matter está funcionando. Assim que estiver, o Home Assistant se reconecta sozinho em até 10 minutos; recarregue {name} em **Configurações › Dispositivos e serviços** ([abrir]({entry_url})) para reconectar na hora.\n\nOu pare de monitorar os dispositivos dela aqui (dá para desfazer em Configurar).",
                        "menu_options": {
                            "stop_watching": "Parar de monitorar os dispositivos de {name}",
                        },
                    }
                },
                "abort": {"failed": "Não foi possível alterar: {error}"},
            },
        },
        "zwave_down": {
            "title": "{name} offline: {devices} sem conexão",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} offline",
                        "description": "{name} não alcança o Z-Wave JS {since}, então {counted}. Verifique se o app Z-Wave JS (Configurações › Aplicativos) ou o seu próprio servidor Z-Wave JS está funcionando e se o stick Z-Wave está conectado. Assim que estiver, o Home Assistant se reconecta sozinho em até 10 minutos; recarregue {name} em **Configurações › Dispositivos e serviços** ([abrir]({entry_url})) para reconectar na hora.\n\nOu pare de monitorar os dispositivos dela aqui (dá para desfazer em Configurar).",
                        "menu_options": {
                            "stop_watching": "Parar de monitorar os dispositivos de {name}",
                        },
                    }
                },
                "abort": {"failed": "Não foi possível alterar: {error}"},
            },
        },
        "integration_down": {
            "title": "{name} não está em execução: {devices} sem conexão",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} não está em execução",
                        "description": "{name} não inicia {since}, então {counted}. {moved} (por exemplo, Zigbee2MQTT), desative ou exclua {name} em **Configurações › Dispositivos e serviços** ([abrir]({entry_url})) e o alerta fecha. Se {name} deveria estar em execução, verifique os logs.\n\nOu pare de monitorar os dispositivos dela aqui (dá para desfazer em Configurar).",
                        "menu_options": {
                            "stop_watching": "Parar de monitorar os dispositivos de {name}",
                        },
                    }
                },
                "abort": {"failed": "Não foi possível alterar: {error}"},
            },
        },
        "abandoned_integration": {
            "title": "Se você não usa mais {name}, pare de monitorá-la",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "Se você não usa mais {name}…",
                        "description": "{count} dispositivos de {name} estão offline há mais de 6 horas{since}. Se você não usa mais {name} — por exemplo, depois de trocar o ZHA pelo Zigbee2MQTT —, o WatchFor pode parar de monitorar essa integração. Se for uma queda, continue monitorando.\n\nRemover ou desabilitar {name} no Home Assistant ([abrir](/config/integrations/integration/{domain})) também resolve isso. O WatchFor nunca remove nem desabilita outra integração.",
                        "menu_options": {
                            "stop_watching": "Parar de monitorar {name} (dispositivos e baterias)",
                            "keep_watching": "Continuar monitorando {name} (não perguntar de novo)",
                        },
                    }
                },
                "abort": {"failed": "Não foi possível alterar: {error}"},
            },
        },
    },
    "services": {
        "acknowledge_incident": {
            "name": "Reconhecer incidente",
            "description": "Reconhece um incidente aberto do WatchFor para interromper o escalonamento.",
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
            "description": "Pausa um monitor do WatchFor (fecha os incidentes abertos dele).",
            "fields": {
                "device_id": device_field,
                "monitor_id": monitor_id_field,
                **entry_fields,
            },
        },
        "resume_monitor": {
            "name": "Retomar monitor",
            "description": "Retoma um monitor do WatchFor pausado e executa uma verificação.",
            "fields": {
                "device_id": device_field,
                "monitor_id": monitor_id_field,
                **entry_fields,
            },
        },
        "check_now": {
            "name": "Verificar agora",
            "description": "Executa imediatamente uma verificação de um monitor do WatchFor.",
            "fields": {
                "device_id": device_field,
                "monitor_id": monitor_id_field,
                **entry_fields,
            },
        },
        "start_maintenance": {
            "name": "Iniciar manutenção",
            "description": "Silencia os alertas do WatchFor por um tempo, por exemplo enquanto você mexe na rede.",
            "fields": {
                "duration": {
                    "name": "Duração",
                    "description": "Minutos (de 5 a 43200).",
                },
                "name": {"name": "Nome", "description": "Exibido no WatchFor."},
                "device_id": {
                    "name": "Monitores",
                    "description": "Deixe vazio para todos os monitores exibidos no Home Assistant.",
                },
                **entry_fields,
            },
        },
        "complete_maintenance": {
            "name": "Encerrar manutenção",
            "description": "Encerra agora a manutenção iniciada pelo Home Assistant.",
            "fields": {
                "window_id": {
                    "name": "ID da janela de manutenção",
                    "description": "Deixe vazio para encerrar todas as manutenções iniciadas por este Home Assistant.",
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
        "title": "“{name}” não está mais no Home Assistant",
        "description": "“{watch}” monitorava **{name}** (`{entity_id}`). Ele foi excluído, renomeado ou pareado de novo, então o WatchFor parou de monitorá-lo.\n\nO que a verificação deve fazer?",
        "menu_options": {
            "use_suggestion": "Usar {suggestion} no lugar",
            "replace": "Substituir por outro sensor…",
            "remove": "Remover desta verificação",
            "wait": "Aguardar um sensor",
        },
        "menu_option_descriptions": {
            "use_suggestion": "{suggestion_id} parece ser o mesmo sensor, pareado de novo ou adicionado recentemente.",
            "replace": "Escolha o sensor que vai ficar no lugar dele.",
            "remove": "A verificação continua monitorando os outros sensores. Se não sobrar nenhum, ela aguarda um novo.",
            "wait": "A verificação fica em silêncio até um novo sensor ser escolhido ou o mesmo voltar. O monitor do WatchFor dela fica pausado, com o histórico mantido.",
        },
    },
    "replace": {
        "title": "Substituir “{name}”",
        "description": "Escolha o sensor que “{watch}” vai monitorar no lugar de {name}. São sugeridos sensores do mesmo tipo; a melhor correspondência já vem preenchida.",
        "data": {"replacement": "Novo sensor"},
    },
}
sensor_aborts = {
    "nothing_gone": "Nada para corrigir: os sensores voltaram ou a verificação mudou.",
    "failed": "Não foi possível alterar a verificação: {error}",
}
z2m_flow = {
    "step": {
        "init": {
            "title": "Ativar a disponibilidade no Zigbee2MQTT?",
            "description": "O Zigbee2MQTT não avisa quando um sensor a bateria fica em silêncio, então um sensor de vazamento sem bateria continuaria parecendo OK. {count} dos seus sensores dependem disso.\n\nAtivar a disponibilidade?",
            "menu_options": {
                "turn_on": "Ativar",
                "in_z2m": "Vou fazer isso no Zigbee2MQTT",
                "not_now": "Agora não",
            },
        },
        "turn_on": {
            "title": "Ativar a disponibilidade",
            "description": "O WatchFor pede ao Zigbee2MQTT para ativar a disponibilidade. Assim, um dispositivo que para de se comunicar aparece como indisponível, e suas verificações percebem isso.\n\n- Dispositivos a bateria que se comunicam raramente podem aparecer offline depois de cerca de {hours} horas. Você pode mudar esse tempo no Zigbee2MQTT (Configurações › Disponibilidade).\n- O Zigbee2MQTT precisa ser reiniciado para isso valer.",
        },
        "restart": {
            "title": "Reiniciar o Zigbee2MQTT?",
            "description": "O Zigbee2MQTT precisa ser reiniciado para a disponibilidade valer (cerca de 30 s sem Zigbee). O WatchFor trata isso como planejado: sem alertas, sem anúncios por voz.",
            "menu_options": {"restart_now": "Reiniciar agora", "later": "Depois"},
        },
    },
    "abort": {
        "z2m_unknown": "O Zigbee2MQTT não está acessível a partir do Home Assistant no momento. Tente de novo quando ele estiver rodando.",
        "z2m_failed": "O Zigbee2MQTT não aceitou: {error}",
        "z2m_restart_later": "A disponibilidade está ativada e passa a valer quando o Zigbee2MQTT reiniciar.",
        "z2m_in_z2m": "Abra o Zigbee2MQTT ([{url}]({url})) › Configurações › Disponibilidade e ative. Esta mensagem some quando estiver ativada.",
        "z2m_in_z2m_no_link": "Abra o Zigbee2MQTT › Configurações › Disponibilidade e ative. Esta mensagem some quando estiver ativada.",
        "z2m_not_now": "OK, agora não. O WatchFor não vai tocar mais no assunto.",
    },
}

S["options"]["step"]["init"]["menu_options"]["gone"] = "Quando sensores somem"
S["options"]["step"]["init"]["menu_option_descriptions"]["gone"] = (
    "O que uma verificação faz quando um sensor é excluído, renomeado ou pareado de novo."
)
S["options"]["step"]["gone"] = {
    "title": "Quando sensores somem",
    "description": "Um sensor pode sair do Home Assistant: um dispositivo removido, uma integração substituída (ZHA → Zigbee2MQTT), uma entidade renomeada. Um sensor renomeado é acompanhado automaticamente; para os outros casos, escolha aqui.\n\nUm incidente funciona como uma tarefa: fica aberto até você substituir o sensor, removê-lo da verificação ou deixar a verificação aguardar um sensor. Resolvê-lo no WatchFor conta como “Aguardar um sensor”: a verificação passa a aguardar, em silêncio, com o monitor do WatchFor dela pausado. Com “Só notificação do Home Assistant”, a verificação aguarda um sensor na hora, e Reparos pergunta o que fazer.",
    "data": {
        "gone_all": "Todos os sensores de uma verificação sumiram",
        "gone_some": "Alguns sensores de uma verificação sumiram",
        "gone_new_sensor": "Uma verificação em espera encontra o mesmo sensor de novo",
    },
    "data_description": {
        "gone_all": "A verificação não protege nada até você agir. Um incidente de aviso fica visível no WatchFor e não conta contra o tempo de atividade; um sensor removido nunca é anunciado em um alto-falante.",
        "gone_some": "A verificação continua monitorando os outros.",
        "gone_new_sensor": "O mesmo dispositivo pareado de novo (mesmo endereço Zigbee ou de rede).",
    },
}
S["options"]["step"]["watch_details"]["data"]["gone_action"] = (
    "Se todos os sensores desta verificação sumirem"
)
S["options"]["step"]["watch_details"]["data_description"]["gone_action"] = (
    "Por exemplo, “Incidente crítico” para seu único detector de fumaça."
)
S["options"]["step"].update(sensor_steps)
S["options"]["abort"].update(sensor_aborts)
S["selector"]["watch_action"]["options"]["fix_sensors"] = "Corrigir sensores ausentes"
S["selector"]["gone_all"] = {
    "options": {
        "critical": "Incidente crítico",
        "warning": "Incidente de aviso",
        "notify": "Só notificação do Home Assistant",
    }
}
S["selector"]["gone_some"] = {
    "options": {
        "notice": "Uma nota na verificação e em Reparos",
        "warning": "Incidente de aviso",
    }
}
S["selector"]["gone_new_sensor"] = {
    "options": {"ask": "Perguntar", "auto": "Usar automaticamente"}
}
S["selector"]["gone_action"] = {
    "options": {
        "default": "Como definido em “Quando sensores somem”",
        "critical": "Incidente crítico",
        "warning": "Incidente de aviso",
        "notify": "Só notificação do Home Assistant",
    }
}
S["issues"]["heartbeat_missing"]["fix_flow"]["step"]["init"] = {
    "title": "O monitor do WatchFor de “{watch}” foi excluído",
    "description": "O monitor do WatchFor por trás de “{watch}” não existe mais, então esta verificação não consegue alertar.",
    "menu_options": {
        "confirm": "Criar o monitor de novo",
        "remove_watch": "Remover a verificação",
    },
}
S["issues"]["watch_sensors_gone"] = {
    "title": "{watch}: “{entities}” não está mais no Home Assistant",
    "fix_flow": {"step": dict(sensor_steps), "abort": dict(sensor_aborts)},
}
S["issues"]["watch_sensors_gone_many"] = {
    "title": "{watch}: {count} sensores não estão mais no Home Assistant",
    "fix_flow": {"step": dict(sensor_steps), "abort": dict(sensor_aborts)},
}
S["issues"]["watch_waiting"] = {
    "title": "{watch} está aguardando um sensor",
    "fix_flow": {
        "step": {
            "init": {
                "title": "{watch} está aguardando um sensor",
                "description": "Todos os sensores de “{watch}” saíram do Home Assistant, então a verificação aguarda um sensor: nada é monitorado, o monitor do WatchFor dela está pausado e o histórico mantido.",
                "menu_options": {
                    "pick": "Escolher um sensor…",
                    "keep_waiting": "Continuar aguardando (sem mais lembretes)",
                    "remove_delete": S["selector"]["watch_action"]["options"][
                        "remove_delete"
                    ],
                    "remove_pause": S["selector"]["watch_action"]["options"][
                        "remove_pause"
                    ],
                },
                "menu_option_descriptions": {
                    "pick": "A verificação passa a monitorá-lo; o monitor do WatchFor dela é retomado.",
                    "keep_waiting": "Para quando você for parear um novo sensor mais tarde.",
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
    "title": "{count} sensores de {from} sumiram. Você os moveu para {to}?",
    "fix_flow": {
        "step": {
            "init": {
                "title": "{count} sensores de {from} sumiram",
                "description": "Parece que você os moveu para {to}. O WatchFor encontrou o mesmo dispositivo para {matched} deles:\n\n{rows}\n\nUse essas correspondências, revise um por um ou deixe as verificações aguardarem sensores.",
                "menu_options": {
                    "use_matches": "Usar as correspondências (os outros aguardam)",
                    "one_by_one": "Um por um…",
                    "wait_all": "Aguardar sensores",
                },
            },
            **sensor_steps,
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["new_sensor"] = {
    "title": "“{watch}” pode usar {new} no lugar de {old}",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Usar o novo sensor?",
                "description": "`{entity_id}` parece ser o mesmo dispositivo que a verificação aguarda. Usar? A verificação passa a monitorá-lo e o monitor do WatchFor dela é retomado.",
            }
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["sensor_back"] = {
    "title": "“{watch}”: {old} voltou ao Home Assistant",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Voltar a monitorar {old}?",
                "description": "`{entity_id}` é exatamente o sensor que a verificação aguarda, de volta ao Home Assistant. Voltar a monitorá-lo? A verificação passa a monitorá-lo e o monitor do WatchFor dela é retomado.",
            }
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["z2m_availability"] = {
    "title": "O Zigbee2MQTT não avisa quando um sensor a bateria fica em silêncio",
    "fix_flow": z2m_flow,
}
S["issues"]["z2m_restart"] = {
    "title": "O Zigbee2MQTT precisa ser reiniciado para a disponibilidade valer",
    "fix_flow": z2m_flow,
}


# ---- 0.6.0: one home, one channel (onboarding, battery levels, homes) ----
S["config"]["step"]["watched"] = {
    "title": "Quase pronto",
    "description": "{headline} O que é monitorado:\n{watched}\n\n{recipient}\n\n{result}\n\nTudo abaixo é opcional; você pode mudar depois no WatchFor.",
    "menu_options": {
        "test_alert": "Me enviar um alerta de teste",
        "telegram": "Receber alertas no Telegram",
        "app": "Receber alertas no app WatchFor",
        "email": "Receber alertas por e-mail",
        "finish": "Concluir a configuração",
    },
    "menu_option_descriptions": {
        "test_alert": "Sai agora, do mesmo jeito que um alerta de verdade.",
        "telegram": "Abre o bot do WatchFor: toque em Iniciar e volte.",
        "app": "Alertas push no seu celular.",
        "email": "Para o e-mail da sua conta WatchFor.",
        "finish": "A casa aparece no WatchFor em segundos.",
    },
}
S["config"]["step"]["app"] = {
    "title": "App WatchFor",
    "description": "1. Instale o app: [Google Play]({play_url}){qr}\n\nEntre com sua conta WatchFor e os alertas desta casa chegam como notificações push. Toque em **Enviar** para voltar.",
}
S["config"]["progress"]["telegram"] = (
    "Abra [o bot do WatchFor no Telegram]({link}) no celular ou no computador e toque em **Iniciar**. Esta janela segue sozinha assim que o Telegram estiver conectado (até 5 minutos)."
)
S["config"]["create_entry"]["created_home_more"] = (
    "O WatchFor agora monitora **{home}** como uma casa só: uma conexão e um relatório para todas as verificações. [Abrir a casa no WatchFor]({home_url}).\n\nTambém foi criado:\n{created}\n\nOs alertas são enviados pelo próprio WatchFor, então chegam mesmo quando cai a energia ou a internet em casa. [O que sai da sua casa]({privacy_url}).\n\nSe o Home Assistant pedir agora para nomear dispositivos e escolher áreas, você pode simplesmente tocar em **Pular e concluir**."
)
S["config"]["create_entry"]["created_home"] = (
    "O WatchFor agora monitora **{home}** como uma casa só: uma conexão e um relatório para todas as verificações. [Abrir a casa no WatchFor]({home_url}).\n\nOs alertas são enviados pelo próprio WatchFor, então chegam mesmo quando cai a energia ou a internet em casa. [O que sai da sua casa]({privacy_url}).\n\nSe o Home Assistant pedir agora para nomear dispositivos e escolher áreas, você pode simplesmente tocar em **Pular e concluir**."
)
S["config"]["step"]["telegram"] = {"title": "Conectar o Telegram"}
S["options"]["step"]["advanced"]["data"]["battery_critical"] = (
    "Limite de bateria crítica"
)
S["options"]["step"]["advanced"]["data"]["battery_critical_safety"] = (
    "Limite crítico dos sensores de segurança"
)
S["options"]["step"]["advanced"]["data_description"]["battery_threshold"] = (
    "Uma bateria nesse nível ou abaixo conta como fraca."
)
S["options"]["step"]["advanced"]["data_description"]["battery_critical"] = (
    "Uma bateria nesse nível ou abaixo é crítica: o WatchFor avisa na hora. Não pode ser maior que o limite de bateria fraca."
)
S["options"]["step"]["advanced"]["data_description"]["battery_critical_safety"] = (
    "O mesmo para as baterias dos sensores de vazamento, fumaça, gás e porta cobertos por uma verificação de segurança: eles avisam antes."
)
S["options"]["error"]["critical_above_low"] = (
    "Um limite crítico não pode ser maior que o limite de bateria fraca."
)
S["options"]["error"]["safety_below_critical"] = (
    "O limite dos sensores de segurança não pode ser menor que o limite crítico."
)
S["options"]["step"]["advanced"]["description"] = "{home_note}"
S["options"]["step"]["gone"]["description"] += "\n\n{home_note}"
S["options"]["step"]["gone"]["data"]["new_safety_sensor"] = (
    "Um novo sensor de vazamento, fumaça ou porta é pareado"
)
S["options"]["step"]["gone"]["data_description"]["new_safety_sensor"] = (
    "Incluí-lo sozinho na verificação de segurança do mesmo tipo, ou perguntar antes em Reparos."
)
S["selector"]["new_safety_sensor"] = {
    "options": {"auto": "Incluir automaticamente", "ask": "Perguntar antes"}
}
S["config"]["step"]["privacy"] = {
    "title": "Nomes dos sensores no WatchFor?",
    "description": "O WatchFor precisa saber quando algo está errado. Ele não precisa saber como seus sensores se chamam. Escolha o que os relatórios para o WatchFor contêm ([o que sai da sua casa]({privacy_url})).\n\nNo modo privado, um alerta diz “Vazamento de água · 1 sensor reports a problem”, e você abre o Home Assistant para ver qual. Você pode mudar isso depois em Configurar › Configurações avançadas.",
    "menu_options": {
        "share_names": "Enviar os nomes dos sensores (alertas mais úteis)",
        "private_names": "Privado: os nomes ficam no Home Assistant",
    },
    "menu_option_descriptions": {
        "share_names": "Os alertas dizem o sensor, o cômodo e o nível da bateria: “Vazamento cozinha: molhado”.",
        "private_names": "Só problemas e números saem da sua casa. Suas próprias verificações se chamam “Watch 1”, “Watch 2”…",
    },
}
S["options"]["step"]["advanced"]["data"]["private_mode"] = (
    "Modo privado: os nomes ficam no Home Assistant"
)
S["options"]["step"]["advanced"]["data_description"]["private_mode"] = (
    "Os relatórios enviam só problemas e números: nenhum nome de sensor, dispositivo ou cômodo, nenhum ID de entidade, nenhuma porcentagem de bateria, e suas próprias verificações se chamam “Watch 1”, “Watch 2”… Um alerta diz então “Vazamento de água · 1 sensor reports a problem”, e você abre o Home Assistant para ver qual."
)
S["issues"]["home_waiting_for_slot"] = {
    "title": "Sua casa no WatchFor está esperando uma vaga",
    "description": "O plano do WatchFor de {organization} não tem vaga livre para casas, então o WatchFor ainda não monitora esta casa como uma casa só. As verificações que já tinham o próprio monitor do WatchFor ficam com ele até lá. Libere uma vaga ou mude de plano; o Home Assistant troca sozinho.",
}
S["issues"]["home_claim_blocked"] = {
    "title": "O WatchFor ainda não conseguiu agrupar as verificações desta casa",
    "description": "{reason}\n\nO WatchFor não mudou nada: cada verificação mantém seu próprio monitor do WatchFor e alerta como antes. Veja suas casas no WatchFor ({url}); o Home Assistant tenta de novo a cada poucas horas.",
}
S["issues"]["home_unmerged"] = {
    "title": "Esta casa não é mais uma casa só no WatchFor",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Agrupar as verificações em uma casa só de novo?",
                "description": "A casa de {organization} não está mais no WatchFor: foi dividida de novo em monitores por verificação, ou excluída. Se foi dividida, cada verificação volta a informar ao seu próprio monitor do WatchFor. Se foi excluída, nada vigia esta casa de fora até você agrupar as verificações de novo. Envie para que voltem a ser uma casa, ou ignore isto para deixar tudo como está.",
            }
        },
        "abort": {"failed": "Não deu certo: {error}"},
    },
}
S["config"]["step"]["package"]["description"] = "\n".join(
    "{plan_line}" if "{free_slots}" in _line else _line
    for _line in S["config"]["step"]["package"]["description"].split("\n")
)
S["config"]["step"]["package"]["data_description"]["device_health"] = (
    "Alerta quando dispositivos deixam de responder (indisponíveis por 15 min) ou uma bateria está com 20 % ou menos."
)
S["config"]["step"]["package"]["data_description"]["suggestions"] = (
    "Verificações prontas para os sensores que encontramos."
)
S["config"]["create_entry"]["created_waiting"] = (
    "Todas as casas do seu plano estão em uso, então por enquanto cada verificação tem seu próprio monitor do WatchFor, como antes:\n{created}\n\nAssim que uma casa ficar livre (remova uma em WatchFor › Casas ou mude para um plano maior), elas viram uma casa sozinhas. Até lá, uma nota em Configurações › Reparos avisa. [O que sai da sua casa]({privacy_url}).\n\nSe o Home Assistant pedir agora para nomear dispositivos e escolher áreas, você pode simplesmente clicar em **Pular e concluir**."
)
S["config"]["create_entry"]["created_home_paused"] = (
    "**{home}** está no WatchFor, mas a casa está **pausada** lá: nenhum alerta sai até você retomá-la ([abrir a casa]({home_url})). Até lá, Configurações › Reparos avisa você.\n\n[O que sai da sua casa]({privacy_url}).\n\nSe o Home Assistant pedir agora para nomear dispositivos e escolher áreas, você pode simplesmente clicar em **Pular e concluir**."
)
S["config"]["error"]["homes_busy"] = (
    "O WatchFor está ocupado agora (requisições demais). Aguarde um momento e clique em Enviar de novo: nada foi configurado duas vezes."
)
S["issues"]["home_paused"] = {
    "title": "Sua casa no WatchFor está pausada",
    "description": "A casa de {organization} está pausada no WatchFor, então nenhum alerta sai para ela, nem mesmo se o Home Assistant ficar offline. O Home Assistant continua enviando relatórios. Retome-a no WatchFor ([abrir a casa]({url})); o histórico e as configurações são mantidos.",
}
S["issues"]["home_too_many_checks"] = {
    "title": "Mais de 64 verificações para uma casa",
    "description": "Uma casa do WatchFor informa no máximo {limit} verificações, e esta tem {count}. As primeiras {limit} entram no relatório da casa; as outras {left} mantêm seu próprio monitor do WatchFor se tinham um e, caso contrário, não são vigiadas de fora. Remova algumas verificações em Configurar para que tudo caiba na casa.",
}
S["issues"]["new_safety_sensor"] = {
    "title": "Sensor novo {sensor}: monitorar em “{watch}”?",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Monitorar {sensor}?",
                "description": "`{entity_id}` acabou de ser pareado e parece com os sensores da verificação de segurança “{watch}”. Envie para incluí-lo, ou ignore isto para deixá-lo de fora.",
            }
        },
        "abort": {
            "failed": "Não deu certo: {error}",
            "nothing_new": "Esse sensor ou essa verificação não existe mais.",
        },
    },
}

# 0.6.7: Repairs notes when WatchFor's answer or address can't be used.
S["issues"]["metrics_unavailable"] = {
    "title": "Não é possível ler os números de disponibilidade do WatchFor",
    "description": (
        "O Home Assistant não conseguiu ler do WatchFor os números de disponibilidade, tempo de resposta e vencimento de {organization}: {error}\n\nTodo o resto continua funcionando, e esses números ficam como foram lidos pela última vez. O Home Assistant tenta de novo a cada 5 minutos; este aviso some quando funcionar."
    ),
}
S["issues"]["ping_refused"] = {
    "title": "O Home Assistant parou de enviar heartbeats ao WatchFor",
    "description": (
        "O WatchFor deu a {organization} um endereço de heartbeat que não está no servidor WatchFor com que esta integração foi configurada ({server}), então o Home Assistant não enviou nada para lá. Até isso ser corrigido, o WatchFor não recebe heartbeat nem relatório desta casa e pode alertar que ela está offline.\n\nSe {server} for o servidor certo, remova a integração WatchFor e adicione de novo, para que o WatchFor dê um endereço novo. Este aviso some assim que um heartbeat sair."
    ),
}
S["issues"]["screenshot_refused"] = {
    "title": "Uma captura de tela do WatchFor não foi carregada",
    "description": (
        "O WatchFor deu ao Home Assistant um link de captura de tela de {monitor} que não está no armazenamento do WatchFor ({host}), então o Home Assistant não o abriu e continua mostrando a última captura. Este aviso some quando uma captura for carregada."
    ),
}
# 0.7: the sensors of the machine Home Assistant runs on.
S["entity"]["sensor"].update(
    {
        "host_cpu": {"name": "CPU"},
        "host_memory": {"name": "Memória"},
        "host_disk": {"name": "Disco"},
        "host_disk_free": {"name": "Espaço livre em disco"},
        "host_database": {"name": "Tamanho do banco de dados"},
    }
)

# 0.7.0: one mode. Home Assistant connects to WatchFor only as a home: no
# monitor per watch, no claim, nothing deleted or re-created per watch.
S["config"]["step"]["api_key"]["description"] = (
    "Crie uma chave no WatchFor: [Settings → API keys]({keys_url}). {scopes}\n\nNão tem conta no WatchFor? [Crie uma gratuitamente]({signup_url})."
)
S["config"]["step"]["access"] = {
    "title": "O que o Home Assistant pode alterar no WatchFor?",
    "description": "Você pode mudar isso depois em Configurar (você entra de novo).",
    "menu_options": {
        "access_write": "Leitura + gravação (recomendado)",
        "access_home_only": "Leitura + só esta casa",
        "access_read": "Somente leitura",
    },
    "menu_option_descriptions": {
        "access_write": "Esta casa, seus monitores, incidentes e manutenção: reconheça e pause pelo Home Assistant.",
        "access_home_only": "Acesso mínimo: o Home Assistant altera só esta casa. Reconheça incidentes e pause monitores no WatchFor.",
        "access_read": "Seus monitores no Home Assistant, mas nenhuma casa no WatchFor: nada vigia esta casa de fora.",
    },
}
S["config"]["error"].pop("plan_limit")
for _key in ("created", "created_partial", "created_waiting"):
    S["config"]["create_entry"].pop(_key)
S["config"]["create_entry"]["created_no_home"] = (
    "O WatchFor Homes ainda não está disponível para sua organização, então o WatchFor ainda não vigia esta casa de fora. Suas verificações são feitas no Home Assistant, e uma nota em Configurações › Reparos avisa quando isso mudar; o Home Assistant pergunta ao WatchFor uma vez por dia.\n\nTambém criado:\n{created}\n\n[Abrir o WatchFor]({dashboard_url}). [O que sai da sua casa]({privacy_url}).\n\nSe o Home Assistant agora pedir para você dar nome aos dispositivos e escolher áreas, basta clicar em **Pular e concluir**."
)
S["config"]["create_entry"]["created_read_only"] = (
    "Seus monitores do WatchFor agora estão no Home Assistant. Com uma conexão somente leitura, o WatchFor não vigia esta casa de fora.\n\n[Abrir o WatchFor]({dashboard_url}). [O que sai da sua casa]({privacy_url}).\n\nSe o Home Assistant agora pedir para você dar nome aos dispositivos e escolher áreas, basta clicar em **Pular e concluir**."
)
S["config"]["step"]["reauth_confirm"]["description"] = (
    "O login do WatchFor para {organization} expirou. Entre novamente para manter os monitores atualizados no Home Assistant. (Enquanto isso, o Home Assistant continuou enviando relatórios ao WatchFor.)"
)
S["options"]["step"]["watch_confirm"]["description"] = (
    "**{preview}**\n\nEntidades abrangidas agora: {count}. Ao salvar, ela entra nas verificações desta casa no WatchFor."
)
S["options"]["step"]["watch_confirm_private"]["description"] = (
    "**{preview}**\n\nEntidades abrangidas agora: {count}. Ao salvar, ela entra nas verificações desta casa no WatchFor.\n\n🔒 Esta verificação inclui uma pessoa, um celular ou um sensor de localização. O WatchFor só fica sabendo que a regra foi atendida — nunca onde alguém está."
)
S["options"]["step"]["presets"]["data"].pop("remove_mode")
S["options"]["step"]["presets"]["data_description"].pop("remove_mode")
for _key in ("silence_minutes",):
    S["options"]["step"]["advanced"]["data"].pop(_key)
    S["options"]["step"]["advanced"]["data_description"].pop(_key)
S["options"]["step"]["advanced"]["data_description"]["extra_tags"] = (
    "Adicionadas às verificações de fora que este Home Assistant criar, por exemplo para agrupar várias casas."
)
S["options"]["step"]["advanced"]["data_description"]["remove_mode"] = (
    "O que acontece com esta casa e as verificações de fora no WatchFor."
)
S["options"]["step"]["gone"]["description"] = (
    "Um sensor pode sair do Home Assistant: um dispositivo removido, uma integração substituída (ZHA → Zigbee2MQTT), uma entidade renomeada. Um sensor renomeado é acompanhado automaticamente; para os outros casos, escolha aqui.\n\nO relatório da casa informa quais sensores sumiram até você substituir o sensor, removê-lo da verificação ou deixar a verificação aguardar um sensor (ela fica então pausada no WatchFor, com o histórico mantido). Com “Só notificação do Home Assistant”, a verificação aguarda um sensor na hora, e Reparos pergunta o que fazer.\n\n{home_note}"
)
S["options"]["step"]["init"]["menu_options"]["access"] = "Acesso"
S["options"]["step"]["init"]["menu_option_descriptions"]["access"] = (
    "O que o Home Assistant pode alterar no WatchFor: leitura + gravação, só esta casa ou somente leitura."
)
S["options"]["step"]["access"] = {
    "title": "Acesso",
    "description": "Agora: **{current}**. Para mudar, entre de novo no WatchFor e escolha o acesso lá. Envie para começar.",
}
S["options"]["abort"]["reauth_started"] = (
    "O Home Assistant pede que você entre de novo no WatchFor: abra a notificação em Configurações."
)
S["options"]["error"].pop("plan_limit")
S["options"]["error"].pop("forbidden")
S["options"]["error"].pop("cannot_connect")
S["selector"]["watch_action"]["options"] = {
    "edit": "Editar",
    "fix_sensors": "Corrigir sensores ausentes",
    "remove": "Remover",
}
S["selector"]["remove_mode"]["options"] = {
    "delete": "Excluir a casa e as verificações criadas",
    "pause": "Pausar a casa (mantém o histórico)",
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
    "Todos os sensores de “{watch}” saíram do Home Assistant, então a verificação aguarda um sensor: nada é monitorado, ela está pausada no WatchFor e o histórico mantido."
)
_waiting["menu_options"] = {
    "pick": "Escolher um sensor…",
    "keep_waiting": "Continuar aguardando (sem mais lembretes)",
    "remove": "Remover a verificação",
}
_waiting["menu_option_descriptions"]["pick"] = (
    "A verificação passa a monitorá-lo; ela continua no WatchFor."
)
S["issues"]["new_sensor"]["fix_flow"]["step"]["init"]["description"] = (
    "`{entity_id}` parece ser o mesmo dispositivo que a verificação aguarda. Usar? A verificação passa a monitorá-lo e continua no WatchFor."
)
S["issues"]["sensor_back"]["fix_flow"]["step"]["init"]["description"] = (
    "`{entity_id}` é exatamente o sensor que a verificação aguarda, de volta ao Home Assistant. Voltar a monitorá-lo? A verificação passa a monitorá-lo e continua no WatchFor."
)
S["issues"]["home_waiting_for_slot"] = {
    "title": "Sua casa no WatchFor está esperando uma vaga",
    "description": "O plano do WatchFor de {organization} não tem vaga livre para casas, então o WatchFor ainda não vigia esta casa. Libere uma vaga ou mude de plano; a casa começa sozinha.",
}
S["issues"]["home_unmerged"] = {
    "title": "Esta casa foi removida do WatchFor",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Adicionar esta casa ao WatchFor de novo?",
                "description": "A casa de {organization} foi removida do WatchFor, então nada a vigia de fora. Envie para adicioná-la de novo, ou ignore isto para deixá-la de fora.",
            }
        },
        "abort": {"failed": "Não deu certo: {error}"},
    },
}
S["issues"]["home_too_many_checks"] = {
    "title": "Verificações não enviadas ao WatchFor: {count}",
    "description": "Uma casa do WatchFor tem no máximo {limit} verificações. Estas ficam acima do limite e não são enviadas ao WatchFor, então nada as vigia de fora: {watches}.\n\nRemova ou combine verificações em Configurar para enviá-las.",
}
S["issues"]["homes_unavailable"] = {
    "title": "O WatchFor Homes ainda não está disponível para sua organização",
    "description": "O WatchFor Homes ainda não está disponível para {organization}, então o WatchFor não vigia esta casa de fora. Suas verificações continuam sendo feitas no Home Assistant, e seus monitores continuam funcionando.\n\nFique no WatchFor para Home Assistant 0.6.x até lá. O Home Assistant pergunta ao WatchFor de novo uma vez por dia; esta nota some quando a casa estiver configurada.",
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
    "description": "O WatchFor Homes ainda não está disponível para {organization}, então o WatchFor não vai alertar você sobre essas verificações. Fique na 0.6.x até lá – a 0.7.0 para os monitores antigos por verificação, e eles iriam alertar.\n\nSuas verificações continuam sendo feitas no Home Assistant e seus monitores continuam funcionando. O Home Assistant pergunta de novo ao WatchFor uma vez por dia; esta nota some quando a casa estiver configurada.",
}
S["config"]["create_entry"]["created_no_home"] = (
    "O WatchFor Homes ainda não está disponível para a sua organização, então o WatchFor não vai alertar você sobre essas verificações. Fique na 0.6.x até lá – a 0.7.0 para os monitores antigos por verificação, e eles iriam alertar. Uma nota em Configurações › Reparos avisa quando isso mudar.\n\nTambém criado:\n{created}\n\n[Abrir o WatchFor]({dashboard_url}). [O que sai da sua casa]({privacy_url}).\n\nSe o Home Assistant pedir agora para nomear dispositivos e escolher áreas, você pode simplesmente apertar **Pular e concluir**."
)
S["issues"]["home_blocked"] = {
    "title": "Esta conexão com o WatchFor não pode adicionar esta casa",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Conectar de novo ao WatchFor?",
                "description": 'O WatchFor recusou adicionar a casa de {organization}: {reason}\n\nIsso acontece com o login de um membro que não é proprietário nem administrador, com uma chave somente leitura ou com uma chave "só esta casa" criada para outro Home Assistant. Confirme para entrar de novo (ou colar uma chave nova) como proprietário ou administrador. O Home Assistant também pergunta de novo uma vez por dia.',
            }
        },
        "abort": {"failed": "Não foi possível: {error}"},
    },
}
S["config"]["error"]["home_refused"] = (
    'O WatchFor recusou adicionar esta casa: este login ou esta chave não pode adicionar casas (um membro que não é proprietário nem administrador, uma chave somente leitura ou uma chave "só esta casa" criada para outro Home Assistant). Entre como proprietário ou administrador, ou use uma chave nova.'
)

# 0.7.0 QA: Homes availability told before the questions (a new install never
# hears about 0.6.x), a refusal at setup with WatchFor's reason and two ways
# on, a reconnect from Repairs that says why (never "expired").
S["config"]["step"]["homes_unavailable"] = {
    "title": "O WatchFor Homes ainda não está disponível",
    "description": "O WatchFor Homes ainda não está disponível para {organization} – suas verificações continuam funcionando no Home Assistant, mas o WatchFor não pode alertar você sobre elas.\n\nVocê pode concluir a configuração agora: o Home Assistant pergunta ao WatchFor uma vez por dia e adiciona esta casa quando o Homes estiver disponível.",
}
S["config"]["step"]["home_refused"] = {
    "title": "O WatchFor não pode adicionar esta casa",
    "description": "O WatchFor recusou adicionar esta casa: {reason}\n\nIsso acontece com o login de um membro que não é proprietário nem administrador, uma chave só de leitura ou uma chave “só esta casa” criada para outro Home Assistant.",
    "menu_options": {
        "refused_finish": "Concluir sem casa (Configurações › Reparos oferece reconectar)",
        "refused_back": "Voltar e conectar como proprietário ou administrador",
    },
}
S["config"]["step"]["reauth_home"] = {
    "title": "Reconecte para o WatchFor poder adicionar esta casa",
    "description": "O WatchFor recusou adicionar a casa de {organization}: {reason}\n\nEntre de novo como proprietário ou administrador da organização, ou cole uma chave de leitura + escrita. Enquanto isso, suas verificações continuam funcionando no Home Assistant.",
}
_tail = S["config"]["create_entry"]["created_no_home"].split("\n\n", 1)[1]
S["config"]["create_entry"]["created_no_home"] = (
    "O WatchFor Homes ainda não está disponível para a sua organização – suas verificações continuam funcionando no Home Assistant, mas o WatchFor não pode alertar você sobre elas. O Home Assistant pergunta ao WatchFor uma vez por dia e adiciona esta casa quando o Homes estiver disponível; enquanto isso, uma nota em Configurações › Reparos avisa."
    + "\n\n"
    + _tail
)
S["config"]["create_entry"]["created_home_blocked"] = (
    "Esta casa não está no WatchFor: o WatchFor recusou adicioná-la ({reason}). Suas verificações continuam funcionando no Home Assistant, mas o WatchFor não pode alertar você sobre elas. Configurações › Reparos oferece reconectar como proprietário ou administrador; o Home Assistant também pergunta de novo uma vez por dia."
    + "\n\n"
    + _tail
)
S["config"]["error"].pop("home_refused")
S["issues"]["homes_unavailable_new"] = {
    "title": "O WatchFor Homes ainda não está disponível para a sua organização",
    "description": "O WatchFor Homes ainda não está disponível para {organization} – suas verificações continuam funcionando no Home Assistant, mas o WatchFor não pode alertar você sobre elas.\n\nO Home Assistant pergunta de novo ao WatchFor uma vez por dia; esta nota some quando a casa estiver configurada.",
}
S["issues"]["home_blocked"]["fix_flow"]["abort"]["reconnect_started"] = (
    "Reconecte para o WatchFor poder adicionar esta casa: abra [o WatchFor em Configurações › Dispositivos e serviços]({url}) e conclua a reconexão lá. Esta nota some quando a casa for adicionada."
)

# QA batch 2: Repairs' own Ignore (in the note's menu) is named, never a
# button this dialog doesn't have.
S["issues"]["home_unmerged"]["fix_flow"]["step"]["init"]["description"] = (
    "A casa de {organization} foi removida do WatchFor, então nada a monitora de fora. Envie para adicioná-la de novo. Para deixá-la de fora, feche isto e escolha **Ignorar** no menu ⋮ desta nota, em Configurações › Reparos."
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
    + "Cole uma chave de API de leitura + escrita de um proprietário ou administrador da organização. O Home Assistant pergunta de novo ao WatchFor na hora.",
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
    "Reconecte para o WatchFor poder adicionar esta casa: abra [o WatchFor em Configurações › Dispositivos e serviços]({url}), escolha ⋮ › **Reconfigurar** e entre como proprietário ou administrador da organização."
)
S["config"]["step"].pop("reauth_home")

# 0.7.1: one set of checks for a watch (Configure and the dashboard's editor).
S["options"]["error"]["value_number"] = "Digite um número, como 20 ou 4,5."
S["options"]["error"]["value_required"] = "Preencha este campo."
S["options"]["error"]["too_long"] = "Está longo demais. Encurte."

# 0.7.3: WatchFor no longer adds a dashboard itself (HACS review). Setup says
# how to add it, in Home Assistant's own words for the buttons.
_DASHBOARD_TIP = "**Seu dashboard do WatchFor:** abra [Configurações › Dashboards](/config/lovelace/dashboards), clique em **Adicionar dashboard**, escolha **WatchFor** e clique em **Criar**. Ele se monta sozinho a partir desta casa."
for _step in (S["config"]["step"]["package"], S["options"]["step"]["monitors"]):
    _step["data"].pop("sidebar_dashboard")
    _step["data_description"].pop("sidebar_dashboard")
S["options"]["step"]["init"]["menu_option_descriptions"]["monitors"] = (
    "Quais monitores do WatchFor viram dispositivos aqui."
)
_visible = S["options"]["step"]["monitors"]["data_description"]
assert "no painel da barra lateral" in _visible["monitors_visible_to"]
_visible["monitors_visible_to"] = _visible["monitors_visible_to"].replace(
    "no painel da barra lateral", "no dashboard do WatchFor"
)
for _key, _text in S["config"]["create_entry"].items():
    _head, _sep, _rest = _text.partition("\n\n")
    S["config"]["create_entry"][_key] = _head + "\n\n" + _DASHBOARD_TIP + _sep + _rest

if __name__ == "__main__":
    write_language("pt-BR", S)
