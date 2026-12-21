"""French strings (writes translations/fr.json; keys must mirror English).

Home Assistant's own French wording, used verbatim (HA frontend 20261125.5 +
core 2026.12.2 translations): Paramètres › Appareils et services, Intégrations,
Ajouter une intégration, Entités, Appareils, Pièces, Étages, Étiquettes,
Corrections (Repairs), Sauvegardes, Système, Tableau de bord, Configurer,
Reconfigurer, Valider (config-flow Submit), Ignorer et terminer (Skip and
finish), Indisponible, Inconnu, Clé API, Disponibilité (uptime %, as HA's
Uptime Kuma integration), Type de moniteur (Uptime Kuma), Statut, Motif.

WatchFor words: monitor = moniteur, watch = surveillance (a rule set up in
Home Assistant; never "moniteur"), heartbeat = signal de vie, acknowledge =
acquitter, resolve = résoudre, probe = sonde, host = serveur, tag = tag
(HA's "Étiquettes" are Home Assistant labels), plan = offre.
Voice: "vous", as Home Assistant French. Typography: no-break space before
: ; ? ! and %, « … » quotes with no-break spaces, straight apostrophe.
"""

from translation_tools import write_language

entry_fields = {
    "config_entry_id": {
        "name": "Organisation WatchFor",
        "description": "Nécessaire uniquement si Home Assistant est connecté à plusieurs organisations WatchFor.",
    }
}
device_field = {
    "name": "Moniteur",
    "description": "Le moniteur WatchFor (appareil) concerné.",
}
monitor_id_field = {
    "name": "ID du moniteur",
    "description": "ID du moniteur WatchFor, si vous ne choisissez pas d'appareil.",
}
incident_field = {
    "name": "ID de l'incident",
    "description": "Le numéro de l'incident. Les automatisations l'obtiennent depuis l'événement `watchfor_incident` (`trigger.event.data.incident_id`).",
}
status_states = {
    "up": "En ligne",
    "degraded": "Dégradé",
    "down": "Hors ligne",
    "paused": "En pause",
    "unknown": "Inconnu",
}
event_states = {
    "incident_opened": "Ouvert",
    "incident_acknowledged": "Acquitté",
    "incident_resolved": "Résolu",
}
reason = {"reason": {"name": "Motif"}}
severity_help = "Les alertes critiques peuvent vous prévenir en urgence ; les avertissements sont plus discrets."
alive_help = "Vous alerte depuis l'extérieur en quelques minutes si Home Assistant tombe en panne ou si le courant ou Internet est coupé. Les redémarrages planifiés ne déclenchent jamais d'alerte."
system_health_help = "Alerte quand des mises à jour attendent depuis 2 semaines, que des corrections sont en attente ou qu'une intégration ne se charge pas."
orphaned_help = "Les appareils d'une intégration désactivée, non chargée ou supprimée restent définitivement à l'état « Indisponible » : ce sont des appareils orphelins, pas des appareils déconnectés."
mcp_section = {
    "advanced": {
        "name": "Avancé : tous les outils WatchFor",
        "data": {"prepare_mcp": "Préparer la connexion WatchFor pour le client MCP"},
        "data_description": {
            "prepare_mcp": "Connecte le serveur MCP de WatchFor ({mcp_url}) via l'intégration Model Context Protocol de Home Assistant. **Attention :** l'IA de Home Assistant reçoit alors tous les outils WatchFor avec les droits de votre compte, y compris la suppression de moniteurs, de règles d'alerte et de pages de statut. Home Assistant ne bloque pas ces outils et ne demande pas de confirmation, et toute personne qui parle à cet assistant, même à la voix, peut les utiliser. Home Assistant prépare la connexion ; vous ajoutez ensuite cette intégration et collez l'adresse."
        },
    }
}
created_tail = "Les alertes arrivent là où vont vos notifications WatchFor (par e-mail par défaut). Dans le [tableau de bord WatchFor]({dashboard_url}), vous pouvez ajouter Slack, Telegram, Discord, ntfy ou un autre des 16 types de canaux. [Ce qui quitte votre maison]({privacy_url}).\n\nSi Home Assistant vous demande maintenant de nommer des appareils et de choisir des pièces, vous pouvez simplement cliquer sur **Ignorer et terminer**."

S = {
    "config": {
        "flow_title": "WatchFor : {name}",
        "step": {
            "user": {
                "title": "Connecter WatchFor",
                "description": "WatchFor surveille votre maison depuis l'extérieur : si Home Assistant tombe en panne ou si le courant ou Internet est coupé, vous recevez quand même une alerte. Vos moniteurs WatchFor apparaissent aussi dans Home Assistant.\n\nPas encore de compte ? Vous pourrez en créer un gratuitement en vous connectant.",
                "menu_options": {
                    "oauth": "Se connecter avec WatchFor (ou créer un compte gratuit)",
                    "api_key": "Utiliser une clé API",
                },
                "menu_option_descriptions": {
                    "oauth": "Recommandé. Ouvre watchfor.io : vous vous connectez ou vous inscrivez, vous autorisez l'accès, puis vous revenez directement ici.",
                    "api_key": "Collez une clé copiée depuis WatchFor → Settings → API keys.",
                },
            },
            "auth": {
                "title": "Se connecter à WatchFor",
                "description": "Une fenêtre WatchFor s'ouvre. Connectez-vous (ou créez un compte gratuit) et autorisez l'accès pour Home Assistant. Vous revenez ensuite directement ici.",
            },
            "api_key": {
                "title": "Coller votre clé API",
                "description": "Créez une clé dans WatchFor : [Settings → API keys]({keys_url}). Choisissez la portée **Read + write** pour que Home Assistant puisse créer ses moniteurs de signal de vie et acquitter les incidents.\n\nPas de compte WatchFor ? [Créez-en un gratuitement]({signup_url}).",
                "data": {"api_key": "Clé API"},
                "data_description": {
                    "api_key": "Commence par wf_live_. Elle est stockée uniquement dans Home Assistant et ne sera plus jamais affichée."
                },
                "sections": {
                    "advanced": {
                        "name": "Options avancées",
                        "data": {"server": "Serveur WatchFor"},
                        "data_description": {
                            "server": "Gardez la valeur par défaut (watchfor.io), sauf si vous utilisez un autre serveur WatchFor."
                        },
                    }
                },
            },
            "read_only": {
                "title": "Clé en lecture seule",
                "description": "Avec une clé en lecture seule, vous verrez vos moniteurs WatchFor dans Home Assistant, mais WatchFor ne pourra pas surveiller cette maison (il faut pour cela une clé avec la portée **Read + write**) et les actions comme l'acquittement d'incidents ne fonctionneront pas.\n\nVous pouvez [créer une clé en écriture]({keys_url}) et la changer plus tard via le menu ⋮ de l'intégration → Reconfigurer. Continuer en lecture seule ?",
            },
            "organization": {
                "title": "Quelle organisation ?",
                "description": "Votre compte WatchFor appartient à plusieurs organisations. Choisissez celle que cette maison doit utiliser.",
                "data": {"organization": "Organisation"},
            },
            "package": {
                "title": "Que doit surveiller WatchFor ?",
                "description": "Tout est déjà coché : cliquez simplement sur **Valider** et WatchFor commence à surveiller. Vous pouvez modifier ce choix à tout moment via Configurer.\n\n**Votre maison vue d'Internet :** {outside}\n**Trouvé dans cette maison :** {found} ; {batteries}.\n**Offre :** {plan} — moniteurs utilisés : {used} sur {limit}, libres : {free_slots}. Chaque surveillance ci-dessous utilise un moniteur.\n\nSeul ce que vous choisissez quitte votre maison, et uniquement sous la forme d'un court motif quand quelque chose ne va pas ([ce qui quitte votre maison]({privacy_url})).",
                "data": {
                    "alive": "Ce Home Assistant est en ligne",
                    "backups": "Sauvegardes",
                    "device_health": "Santé des appareils",
                    "system_health": "Santé du système",
                    "zigbee": "Coordinateur Zigbee",
                    "suggestions": "À surveiller aussi depuis l'extérieur",
                    "check_reachable": "Vérifier si mon Home Assistant est accessible depuis Internet",
                    "show_monitors": "Afficher mes moniteurs et serveurs WatchFor dans Home Assistant",
                    "sidebar_dashboard": "Afficher WatchFor dans la barre latérale",
                    "monitor_scope": "Quels moniteurs",
                },
                "data_description": {
                    "alive": alive_help,
                    "backups": "Alerte quand une sauvegarde automatique échoue ou qu'aucune n'a réussi depuis 3 jours. Coché uniquement si les sauvegardes automatiques sont configurées (Paramètres › Système › Sauvegardes) — sinon l'alerte serait immédiate.",
                    "device_health": "Alerte quand des appareils se déconnectent (indisponibles pendant 15 min) ou qu'une batterie passe sous 20 %.",
                    "system_health": system_health_help,
                    "zigbee": "Une seule alerte quand le pont Zigbee2MQTT ou ZHA s'arrête pendant 2 minutes — au lieu d'une par appareil Zigbee.",
                    "suggestions": "Des surveillances prêtes à l'emploi pour les capteurs trouvés. Chacune est un moniteur WatchFor.",
                    "check_reachable": "Envoie une fois votre adresse Internet aux sondes de WatchFor pour la tester. Laissez la case décochée si vous préférez ne pas l'envoyer.",
                    "show_monitors": "Chaque moniteur devient un appareil avec un capteur de problème, un événement d'incident, un interrupteur de pause et un bouton « Vérifier maintenant ».",
                    "sidebar_dashboard": "Ajoute un tableau de bord WatchFor à la barre latérale. Il se construit tout seul ; vous pouvez le modifier ou le masquer comme n'importe quel tableau de bord.",
                    "monitor_scope": "Votre organisation compte {monitors} moniteurs. Pour que Home Assistant reste rapide, n'affichez que les moniteurs avec le tag home-assistant (les problèmes de tous les moniteurs apparaissent quand même dans la carte WatchFor et les capteurs).",
                },
                "sections": {
                    "advanced": {
                        "name": "Options avancées",
                        "data": {
                            "device_integrations": "La santé des appareils surveille les appareils de",
                            "ignore_orphaned": "Ignorer les appareils des intégrations inactives",
                            "extra_tags": "Tags supplémentaires",
                        },
                        "data_description": {
                            "device_integrations": "Décochez les intégrations qui ne vous intéressent pas, par exemple celle que vous êtes en train de supprimer.",
                            "ignore_orphaned": orphaned_help,
                            "extra_tags": "Ajoutés à chaque moniteur créé ici, par exemple pour regrouper plusieurs maisons.",
                        },
                    }
                },
            },
            "outside": {
                "title": "Votre maison vue d'Internet",
                "description": "{result}",
                "data": {
                    "outside_checks": "Vérifier mon adresse d'accès à distance depuis l'extérieur"
                },
                "data_description": {
                    "outside_checks": "Une vérification HTTPS toutes les 5 minutes et une vérification de l'expiration du certificat depuis {region}, la région de sondes la plus proche de vous. Utilise 2 moniteurs."
                },
            },
            "reauth_confirm": {
                "title": "Se reconnecter à WatchFor",
                "description": "La connexion WatchFor de {organization} a expiré. Reconnectez-vous pour que les moniteurs restent à jour dans Home Assistant. (Entre-temps, Home Assistant a continué d'envoyer ses signaux de vie à WatchFor.)",
            },
        },
        "progress": {
            "analyze": "Analyse de votre offre, de vos appareils et de l'accessibilité de Home Assistant depuis Internet… (quelques secondes)",
        },
        "error": {
            "invalid_server": "Utilisez une adresse https:// (http simple uniquement pour un serveur sur cet ordinateur).",
            "invalid_auth": "Cette clé ne fonctionne pas. Vérifiez que vous avez copié la clé entière et qu'elle n'a pas été révoquée.",
            "cannot_connect": "Impossible de joindre WatchFor. Vérifiez la connexion Internet de Home Assistant et réessayez.",
            "plan_limit": "Moniteurs nécessaires : {needed}, libres dans votre offre : {free_slots}. Décochez quelques éléments ou passez à une offre supérieure.",
            "unknown": "Une erreur inattendue s'est produite. Réessayez.",
        },
        "abort": {
            "already_configured": "Cette organisation WatchFor est déjà connectée.",
            "reauth_successful": "Reconnexion réussie. Tout est revenu à la normale.",
            "reconfigure_successful": "Enregistré.",
            "wrong_organization": "Cette clé ou ce compte appartient à une autre organisation WatchFor. Utilisez une clé ou un compte de l'organisation connectée initialement.",
            "oauth_unavailable": "La connexion avec WatchFor n'est pas disponible pour le moment. Utilisez plutôt une clé API.",
            "no_organization": "Votre compte WatchFor n'a pas encore d'organisation. Terminez l'inscription sur watchfor.io, puis ajoutez à nouveau l'intégration.",
            "cannot_connect": "Impossible de joindre WatchFor. Réessayez dans une minute.",
            "user_rejected_authorize": "Vous n'avez pas autorisé l'accès dans WatchFor. Réessayez ou utilisez une clé API.",
            "oauth_error": "La connexion à WatchFor a échoué. Réessayez ou utilisez une clé API.",
            "oauth_failed": "La connexion à WatchFor a échoué. Réessayez ou utilisez une clé API.",
            "oauth_unauthorized": "WatchFor n'a pas accepté la connexion. Réessayez ou utilisez une clé API.",
            "oauth_timeout": "WatchFor a mis trop de temps à répondre. Réessayez ou utilisez une clé API.",
            "authorize_url_timeout": "WatchFor a mis trop de temps à répondre. Réessayez ou utilisez une clé API.",
            "no_url_available": "Home Assistant ne connaît pas sa propre adresse, la connexion ne peut donc pas revenir ici. Utilisez plutôt une clé API.",
            "missing_configuration": "La connexion avec WatchFor n'est pas configurée. Utilisez plutôt une clé API.",
            "missing_credentials": "La connexion avec WatchFor n'est pas configurée. Utilisez plutôt une clé API.",
            "oauth_implementation_unavailable": "La connexion avec WatchFor n'est pas disponible pour le moment. Utilisez plutôt une clé API.",
        },
        "create_entry": {
            "created": "WatchFor surveille maintenant votre maison. Créé dans WatchFor :\n{created}\n\n"
            + created_tail,
            "created_partial": "WatchFor surveille maintenant votre maison. Créé dans WatchFor :\n{created}\n\nNon créé :\n{failed}\n\n"
            + created_tail,
            "default": "WatchFor est connecté.",
        },
    },
    "options": {
        "step": {
            "init": {
                "title": "WatchFor",
                "menu_options": {
                    "add_watch": "Ajouter une surveillance",
                    "manage_watches": "Modifier ou supprimer des surveillances",
                    "sensor_groups": "Groupes de capteurs : jugés par WatchFor",
                    "presets": "Surveillances intégrées (en ligne, sauvegardes, appareils, système, Zigbee)",
                    "devices": "Santé des appareils et Zigbee",
                    "monitors": "Moniteurs affichés dans Home Assistant",
                    "ai": "Connecter des assistants IA",
                    "advanced": "Paramètres avancés",
                },
                "menu_option_descriptions": {
                    "add_watch": "Une alerte depuis l'extérieur quand quelque chose ne va pas chez vous — une fuite, une porte restée ouverte, un congélateur trop chaud.",
                    "manage_watches": "Modifier la règle d'une surveillance ou la supprimer.",
                    "sensor_groups": "Les surveillances que WatchFor juge d’après les valeurs de vos capteurs, et les capteurs envoyés par Home Assistant.",
                    "presets": "Activer ou désactiver les surveillances prêtes à l'emploi.",
                    "devices": "Les intégrations que surveille la santé des appareils, les appareils orphelins à ignorer, les coordinateurs Zigbee.",
                    "monitors": "Les moniteurs WatchFor qui deviennent des appareils ici, et le tableau de bord de la barre latérale.",
                    "ai": "Demandez à un assistant IA « Qu'est-ce qui est en panne ? » ou laissez-le acquitter des incidents.",
                    "advanced": "Délais, seuils, appareils ignorés et ce qui se passe à la suppression.",
                },
            },
            "add_watch": {
                "title": "Ajouter une surveillance",
                "description": "Choisissez n'importe quel élément de votre maison — entités, appareils, pièces, étages ou étiquettes — et indiquez à WatchFor quand alerter. WatchFor alerte depuis l'extérieur : cela fonctionne même quand votre téléphone ne peut pas joindre la maison. Les personnes, téléphones et capteurs de localisation ne sont inclus que si vous les choisissez un par un.",
                "data": {
                    "name": "Nom",
                    "target": "Que surveiller",
                    "integration": "Uniquement les entités de cette intégration",
                    "condition": "Alerter quand",
                },
                "data_description": {
                    "name": "Affiché dans les alertes, par exemple « Congélateur trop chaud ».",
                    "target": "Les pièces, étages, étiquettes et appareils incluent leurs entités — y compris celles ajoutées plus tard.",
                    "integration": "Facultatif, par exemple mqtt pour les appareils Zigbee2MQTT.",
                    "condition": "Ce qui compte comme un problème.",
                },
            },
            "watch_details": {
                "title": "Réglages de la condition",
                # QA 0.7.1: how urgent is set in WatchFor per group (describe.py).
                "description": "{urgency}",
                "data": {
                    "below_value": "Inférieur à",
                    "above_value": "Supérieur à",
                    "state": "État",
                    "value": "Valeur",
                    "attribute": "Attribut",
                    "for_minutes": "Dure au moins",
                    "stale_hours": "Sans nouvelles depuis plus de",
                    "stale_basis": "Compte comme signe de vie",
                },
                "data_description": {
                    "below_value": "Un nombre dans l'unité de l'entité, par exemple 20 pour 20 %.",
                    "above_value": "Un nombre dans l'unité de l'entité, par exemple -12 pour un congélateur.",
                    "state": "Choisissez l'état tel que l'entité l'affiche — pour une porte : Ouvert ou Fermé.",
                    "value": "La valeur d'attribut qui déclenche l'alerte.",
                    "attribute": "Tel qu'affiché sous Attributs dans les détails de l'entité.",
                    "for_minutes": "Ignorer les écarts brefs : n'alerter que si cela dure au moins ce temps.",
                    "stale_basis": "Ce qui montre que l'entité est toujours en vie.",
                },
            },
            "watch_schedule": {
                "title": "Doit avoir lieu avant",
                # QA 0.7.1: how urgent is set in WatchFor per group (describe.py).
                "description": "{urgency}",
                "data": {
                    "deadline": "Heure limite (chaque jour)",
                    "trigger": "Ce qui doit se produire",
                    "for_minutes": "Délai de grâce après l'heure limite",
                },
                "data_description": {
                    "deadline": "Dans le fuseau horaire de Home Assistant.",
                    "trigger": "L'une des automatisations choisies s'exécute, ce que vous avez choisi change d'état, ou un événement personnalisé est déclenché.",
                    "for_minutes": "WatchFor alerte ce nombre de minutes après l'heure limite si rien ne s'est encore produit.",
                },
            },
            "watch_event": {
                "title": "Quel événement ?",
                "data": {"event_type": "Type d'événement"},
                "data_description": {
                    "event_type": "L'event_type que déclenche votre automatisation ou votre script, par exemple backup_finished."
                },
            },
            "watch_state_to": {
                "title": "Quel état ?",
                "data": {"state": "État à atteindre"},
                "data_description": {
                    "state": "Laissez vide si n'importe quel changement compte."
                },
            },
            "watch_confirm": {
                "title": "Tout est correct ?",
                "description": "**{preview}**\n\nCette surveillance couvre actuellement {count}. L'enregistrement crée un moniteur WatchFor.",
            },
            "watch_confirm_private": {
                "title": "Tout est correct ?",
                "description": "**{preview}**\n\nCette surveillance couvre actuellement {count}. L'enregistrement crée un moniteur WatchFor.\n\n🔒 Cette surveillance inclut une personne, un téléphone ou un capteur de localisation. WatchFor apprend seulement que la condition est remplie — jamais où se trouve quelqu'un.",
            },
            "sensor_groups": {
                "title": "Groupes de capteurs : jugés par WatchFor",
                "description": "WatchFor juge ces surveillances avec les groupes de capteurs configurés dans WatchFor (fuite d’eau, fumée, batteries, appareils hors ligne…). Home Assistant envoie les valeurs des capteurs listés — toutes les quelques minutes, et immédiatement pour les changements de fuite, de fumée, de gaz et de CO — et ne juge plus ces surveillances lui-même. Chaque nom ouvre les règles de cette surveillance dans WatchFor.\n\n{watches}\n\nEnvoyé pour chaque capteur : nom, ID d’entité (sauf si désactivé dans les paramètres avancés), pièce, type, valeur ou état, unité et date du dernier changement. Capteurs de mouvement, d’occupation, de présence et autres capteurs sans valeur utile : seulement s’ils sont en ligne. Jamais envoyé : attributs, personnes, téléphones, lieux. [Ce qui quitte votre maison]({privacy_url})",
            },
            "manage_watches": {
                "title": "Modifier ou supprimer une surveillance",
                "data": {"watch": "Surveillance", "action": "Que faire"},
            },
            "presets": {
                "title": "Surveillances intégrées",
                "data": {
                    "alive": "Ce Home Assistant est en ligne",
                    "backups": "Sauvegardes",
                    "device_health": "Santé des appareils",
                    "system_health": "Santé du système",
                    "zigbee": "Coordinateur Zigbee",
                    "remove_mode": "Quand vous en désactivez une",
                },
                "data_description": {
                    "alive": alive_help,
                    "backups": "Alerte quand une sauvegarde automatique échoue ou qu'aucune n'a réussi depuis 3 jours. Nécessite les sauvegardes automatiques (Paramètres › Système › Sauvegardes).",
                    "device_health": "Alerte quand des appareils se déconnectent ou qu'une batterie est faible (seuils dans Paramètres avancés).",
                    "system_health": system_health_help,
                    "zigbee": "Une seule alerte quand le pont Zigbee2MQTT ou ZHA s'arrête pendant 2 minutes ; la santé des appareils ne liste alors plus chaque appareil Zigbee.",
                    "remove_mode": "Ce qu'il advient du moniteur WatchFor d'une surveillance que vous désactivez.",
                },
            },
            "devices": {
                "title": "Santé des appareils et Zigbee",
                "description": "La santé des appareils signale deux choses : les **appareils qui passent hors ligne** (restent indisponibles) et les **batteries faibles**. Choisissez les intégrations pour chacun des deux — les nombres indiquent combien d'appareils chacune compte ici. Sur les nouvelles installations, les téléphones (Mobile App) sont exclus de la vérification des batteries : un téléphone presque déchargé, c'est normal. Les intégrations désactivées ou supprimées sont ignorées automatiquement.",
                "data": {
                    "scope_quick": "Choix rapide",
                    "battery_integrations": "Batteries faibles : vérifier les batteries de",
                    "device_integrations": "Appareils hors ligne : surveiller les appareils de",
                    "ignore_orphaned": "Ignorer les appareils des intégrations inactives",
                    "ignore_media_devices": "Ne pas considérer les téléviseurs, enceintes et consoles comme hors ligne",
                    "coordinators": "Coordinateurs Zigbee à surveiller",
                },
                "data_description": {
                    "scope_quick": "« Garder les listes ci-dessous » utilise vos coches ; les autres choix remplacent les deux listes quand vous validez.",
                    "battery_integrations": "Seules comptent les intégrations également cochées ci-dessus. Les intégrations ajoutées plus tard sont aussi vérifiées.",
                    "device_integrations": "Les intégrations ajoutées plus tard sont aussi surveillées.",
                    "ignore_orphaned": orphaned_help,
                    "ignore_media_devices": "Ils sont souvent éteints. Ils restent visibles dans les détails de la santé des appareils, comme « non comptés ».",
                    "coordinators": "Utilisé par la surveillance « Coordinateur Zigbee » (Surveillances intégrées). Si ZHA n'a jamais démarré depuis le lancement de Home Assistant, il n'est pas compté — la santé du système le signale.",
                },
            },
            "monitors": {
                "title": "Moniteurs affichés dans Home Assistant",
                "description": "Afficher moins de moniteurs permet à Home Assistant de rester rapide. Les problèmes de tous les moniteurs remontent quand même dans la carte WatchFor et les capteurs de l'organisation.",
                "data": {
                    "monitor_scope": "Afficher",
                    "monitor_tags": "Tags",
                    "show_hosts": "Afficher les serveurs (hôtes)",
                    "sidebar_dashboard": "Afficher WatchFor dans la barre latérale",
                    "monitors_visible_to": "Qui voit les moniteurs et les incidents",
                },
                "data_description": {
                    "monitor_tags": "Utilisé seulement si vous affichez les moniteurs par tag.",
                    "sidebar_dashboard": "Le tableau de bord WatchFor ajouté par cette intégration. Le désactiver supprime ce tableau de bord ; ceux que vous avez créés vous-même ne sont jamais modifiés.",
                    "monitors_visible_to": "Administrateurs uniquement : les autres utilisateurs de Home Assistant et les assistants vocaux ne voient que la santé de votre maison (les surveillances et leur état) dans la carte WatchFor, le tableau de bord de la barre latérale et Assist, et le journal et les événements d'incident ne nomment aucun moniteur. Home Assistant ne peut pas cacher des entités à certains utilisateurs : les appareils WatchFor restent donc visibles par tous, chaque moniteur et serveur affiché ici, et l'organisation avec son nom, ses compteurs, ses événements d'incident et son calendrier de maintenance. « Aucun » ci-dessus retire les moniteurs et les serveurs.",
                },
            },
            "ai": {
                "title": "Connecter des assistants IA",
                "description": "**Déjà opérationnel :** votre assistant IA ({agents}) peut lire WatchFor — demandez-lui « Qu'est-ce qui est en panne ? » ou « Mon site web est-il en ligne ? ». Pour qu'il puisse acquitter des incidents, démarrer une maintenance ou créer des surveillances, activez **Autoriser Assist à faire des modifications** dans les paramètres avancés. Même alors, seuls les administrateurs de Home Assistant le peuvent, et l'assistant demande d'abord confirmation.",
                "sections": mcp_section,
            },
            "ai_no_agent": {
                "title": "Connecter des assistants IA",
                "description": "Aucun agent de conversation IA pour l'instant. Ajoutez-en un (OpenAI, Google Gemini, Anthropic, Ollama…) dans Paramètres › Appareils et services, autorisez-le à contrôler Home Assistant, puis demandez-lui « Qu'est-ce qui est en panne ? ». Assist, l'assistant intégré de Home Assistant sans IA, ne comprend pas ces questions.",
                "sections": mcp_section,
            },
            "advanced": {
                "title": "Paramètres avancés",
                "data": {
                    "assist_actions": "Autoriser Assist à faire des modifications",
                    "voice_acknowledge": "Autoriser l'acquittement vocal des incidents",
                    "report_ok_items": "Inclure aussi les capteurs sans problème dans les rapports",
                    "send_entity_ids": "Envoyer les ID d’entité avec les valeurs des capteurs",
                    "poll_interval": "Interroger WatchFor toutes les",
                    "silence_minutes": "Alerter quand Home Assistant reste silencieux pendant",
                    "restart_grace_minutes": "Un redémarrage planifié peut durer jusqu'à",
                    "unavailable_minutes": "Un appareil est considéré comme disparu après",
                    "include_unknown": "Compter aussi « Inconnu » comme disparu",
                    "battery_threshold": "Seuil de batterie faible",
                    "exclude_entities": "Ignorer ces entités",
                    "exclude_devices": "Ignorer ces appareils",
                    "update_days": "Les mises à jour peuvent attendre",
                    "backup_max_age_hours": "Alerter quand la dernière sauvegarde date de plus de",
                    "extra_tags": "Tags supplémentaires sur les moniteurs créés ici",
                    "remove_mode": "Quand cette intégration est supprimée",
                },
                "data_description": {
                    "assist_actions": "Permet à un assistant IA d'acquitter des incidents, de démarrer une maintenance et de créer des surveillances quand un administrateur de Home Assistant le lui demande. Il demande confirmation avant d'agir, mais un texte venant de WatchFor pourrait le tromper : n'activez cette option que si vous en avez besoin. Désactivée : il peut seulement lire WatchFor.",
                    "voice_acknowledge": "Les assistants vocaux ne savent pas qui parle : par défaut, ils peuvent seulement lire WatchFor. Activez cette option pour leur permettre aussi d'acquitter des incidents — rien d'autre.",
                    "report_ok_items": "Chaque rapport envoyé à WatchFor liste les capteurs surveillés qui ont un problème ; avec cette option, il liste aussi ceux qui vont bien (nom, pièce, état), jusqu'à 10 Ko. Désactivé : uniquement les problèmes et les totaux.",
                    "send_entity_ids": "Uniquement pour les surveillances que WatchFor juge (groupes de capteurs) : les rapports contiennent l’ID d’entité de chaque capteur (p. ex. binary_sensor.kitchen_leak), utile pour l’assistance. Désactivé : seulement une clé impossible à relier (les noms sont toujours envoyés).",
                    "poll_interval": "Fréquence à laquelle Home Assistant demande les nouveautés à WatchFor (toutes les 60 s ≈ 1 à 2 requêtes par minute).",
                    "silence_minutes": "La surveillance « Home Assistant en ligne » alerte quand WatchFor ne reçoit rien pendant ce temps. Avec ces réglages et votre forfait, WatchFor alerte après environ {alive_detect} min sans contact.",
                    "restart_grace_minutes": "L'attente la plus longue après un redémarrage. Un redémarrage planifié ouvre une fenêtre de maintenance de cette durée, pour qu'il ne déclenche pas d'alerte ; elle se termine dès que Home Assistant est de retour. Les vérifications jugent dès que tous les appareils qui étaient en ligne sont de retour, au plus tard après ce délai.",
                    "unavailable_minutes": "La santé des appareils considère un appareil comme disparu quand il reste indisponible pendant ce temps.",
                    "include_unknown": "Certaines intégrations affichent « Inconnu » au lieu d'« Indisponible » quand un appareil a disparu.",
                    "battery_threshold": "La santé des appareils alerte quand une batterie passe sous ce seuil.",
                    "exclude_entities": "Jamais prises en compte par la santé des appareils ni par la santé du système.",
                    "exclude_devices": "Jamais pris en compte par la santé des appareils — par exemple un appareil débranché exprès.",
                    "update_days": "La santé du système alerte quand une mise à jour attend plus longtemps que cela.",
                    "backup_max_age_hours": "La surveillance Sauvegardes alerte quand la dernière sauvegarde automatique réussie est plus ancienne.",
                    "extra_tags": "Ajoutés à chaque moniteur WatchFor créé par ce Home Assistant, par exemple pour regrouper plusieurs maisons.",
                    "remove_mode": "Ce qu'il advient des moniteurs WatchFor créés par ce Home Assistant.",
                },
            },
        },
        "error": {
            "attribute_private": "Les attributs de localisation (latitude, adresse…) ne peuvent pas être surveillés — ils quitteraient votre maison.",
            "target_required": "Choisissez au moins une entité, un appareil, une pièce, un étage, une étiquette ou une intégration.",
            "plan_limit": "Votre offre WatchFor n'a plus de moniteur libre. Supprimez une surveillance ou passez à une offre supérieure.",
            "forbidden": "WatchFor a refusé : cette clé ou ce compte ne peut pas créer de moniteurs (accès en écriture nécessaire).",
            "cannot_connect": "Impossible de joindre WatchFor. Réessayez.",
        },
        "abort": {
            "ai_done": "Rien n'a changé. Les outils WatchFor restent disponibles pour votre assistant IA.",
            "mcp_ready": "C'est prêt. Ajoutez maintenant l'intégration Model Context Protocol (Paramètres › Appareils et services › Ajouter une intégration, ou [ce lien]({start_url})), collez {mcp_url}, choisissez **WatchFor** quand des identifiants vous sont demandés et autorisez l'accès. Activez-la ensuite dans les paramètres de votre agent de conversation.",
            "mcp_failed": "Impossible de préparer la connexion : {error}",
            "not_loaded": "WatchFor ne fonctionne pas pour le moment (vérifiez la connexion), les surveillances ne peuvent donc pas être modifiées.",
        },
    },
    "selector": {
        "device_scope_quick": {
            "options": {
                "keep": "Garder les listes ci-dessous",
                "only_mqtt": "Uniquement MQTT (Zigbee2MQTT)",
                "none": "Aucune (ni appareils hors ligne, ni batteries)",
                "all": "Toutes les intégrations",
            }
        },
        "monitors_visible_to": {
            "options": {
                "everyone": "Tout le monde",
                "admins": "Administrateurs uniquement",
            }
        },
        "monitor_scope": {
            "options": {
                "all": "Tous les moniteurs",
                "tags": "Uniquement les moniteurs avec ces tags",
                "none": "Aucun",
            }
        },
        "condition": {
            "options": {
                "below": "une valeur numérique passe sous…",
                "above": "une valeur numérique dépasse…",
                "state_is": "l'état est…",
                "state_not": "l'état n'est pas…",
                "unavailable": "l'entité est indisponible ou inconnue",
                "stale": "l'entité ne signale plus rien",
                "attribute_is": "un attribut est égal à…",
                "happens_by": "quelque chose n'a pas eu lieu avant une heure donnée, chaque jour",
            }
        },
        "stale_basis": {
            "options": {
                "last_reported": "Tout signalement (même si la valeur ne change pas)",
                "last_updated": "Toute mise à jour",
                "last_changed": "Un changement de valeur",
            }
        },
        "trigger": {
            "options": {
                "state": "Ce que j'ai choisi change d'état",
                "automation": "L'une des automatisations choisies s'exécute",
                "event": "Un événement personnalisé est déclenché",
            }
        },
        "watch_action": {
            "options": {
                "edit": "Modifier",
                "remove_delete": "Retirer et supprimer son moniteur WatchFor",
                "remove_pause": "Retirer et mettre en pause son moniteur WatchFor (historique conservé)",
                "remove_keep": "Retirer, mais garder le moniteur WatchFor",
            }
        },
        "remove_mode": {
            "options": {
                "delete": "Supprimer les moniteurs qu'elle a créés",
                "pause": "Les mettre en pause (historique conservé)",
                "keep": "Les laisser actifs",
            }
        },
    },
    "entity": {
        "binary_sensor": {
            "monitor_problem": {
                "name": "Statut",
                "state_attributes": {
                    "status": {"name": "Statut WatchFor", "state": status_states},
                    "maintenance": {"name": "En maintenance"},
                    "last_check_failed": {
                        "name": "Dernière vérification échouée (non confirmée)"
                    },
                    "reason": {"name": "Raison"},
                    "incident_id": {"name": "Incident"},
                    "incident_url": {"name": "Incident dans WatchFor"},
                    "since": {"name": "Depuis"},
                    "severity": {
                        "name": "Gravité",
                        "state": {"critical": "Critique", "warning": "Avertissement"},
                    },
                    "locations": {"name": "Emplacements en échec"},
                    "last_incident_id": {"name": "Dernier incident"},
                    "last_incident_reason": {"name": "Raison du dernier incident"},
                    "last_incident_since": {"name": "Début du dernier incident"},
                    "last_incident_resolved_at": {"name": "Dernier incident résolu"},
                },
            },
            "host_online": {
                "name": "En ligne",
                "state_attributes": {
                    "status": {
                        "name": "Statut WatchFor",
                        "state": {
                            "online": "En ligne",
                            "stale": "En retard",
                            "offline": "Hors ligne",
                            "never": "Jamais vu",
                        },
                    }
                },
            },
            "organization_problem": {"name": "Statut global"},
            "watch": {"state_attributes": reason},
            "watch_alive": {
                "name": "Home Assistant en ligne",
                "state_attributes": reason,
            },
            "watch_backups": {"name": "Sauvegardes", "state_attributes": reason},
            "watch_device_health": {
                "name": "Santé des appareils",
                "state_attributes": reason,
            },
            "watch_system_health": {
                "name": "Santé du système",
                "state_attributes": reason,
            },
            "watch_zigbee": {"name": "Coordinateur Zigbee", "state_attributes": reason},
        },
        "sensor": {
            "open_incidents": {
                "name": "Incidents ouverts",
                "unit_of_measurement": "incidents",
            },
            "monitors_down": {
                "name": "Moniteurs hors ligne",
                "unit_of_measurement": "moniteurs",
            },
            "monitors_degraded": {
                "name": "Moniteurs dégradés",
                "unit_of_measurement": "moniteurs",
            },
            "monitors_total": {"name": "Moniteurs"},
            "health_score": {"name": "Score de santé"},
            "monitor_status": {"name": "Statut WatchFor", "state": status_states},
            "response_time": {"name": "Temps de réponse"},
            "uptime_30d": {"name": "Disponibilité (30 jours)"},
            "last_check": {"name": "Dernière vérification"},
            "ssl_days_left": {"name": "Validité restante du certificat"},
            "ssl_expires": {"name": "Expiration du certificat"},
            "domain_days_left": {"name": "Validité restante du domaine"},
            "domain_expires": {"name": "Expiration du domaine"},
            "cpu": {"name": "CPU"},
            "memory": {"name": "Mémoire"},
            "disk": {"name": "Disque"},
            "last_seen": {"name": "Dernier contact"},
        },
        "switch": {"monitoring": {"name": "Supervision"}},
        "button": {"check_now": {"name": "Vérifier maintenant"}},
        "event": {
            "incident": {
                "name": "Incident",
                "state_attributes": {"event_type": {"state": event_states}},
            },
            "organization_incident": {
                "name": "Incident",
                "state_attributes": {"event_type": {"state": event_states}},
            },
        },
        "image": {"screenshot": {"name": "Dernière capture d'écran"}},
        "calendar": {"maintenance": {"name": "Maintenance"}},
    },
    "device_automation": {
        "trigger_type": {
            "went_down": "Est passé hors ligne",
            "recovered": "Est revenu en ligne",
            "certificate_expires": "Le certificat expire dans le nombre de jours indiqué ou moins",
            "domain_expires": "Le domaine expire dans le nombre de jours indiqué ou moins",
            "incident_opened": "Incident ouvert",
            "incident_acknowledged": "Incident acquitté",
            "incident_resolved": "Incident résolu",
            "went_offline": "Le serveur est passé hors ligne",
            "came_online": "Le serveur est revenu en ligne",
            "disk_above": "L'utilisation du disque a dépassé le pourcentage indiqué",
            "watch_problem": "{entity_name} signale un problème",
            "watch_ok": "{entity_name} est de nouveau OK",
        },
        "condition_type": {
            "is_down": "Est hors ligne",
            "is_up": "Est en ligne",
            "certificate_within": "Le certificat expire dans le nombre de jours indiqué ou moins",
            "domain_within": "Le domaine expire dans le nombre de jours indiqué ou moins",
            "has_open_incident": "A un incident ouvert",
            "is_offline": "Le serveur est hors ligne",
            "is_online": "Le serveur est en ligne",
            "disk_above": "L'utilisation du disque dépasse le pourcentage indiqué",
            "watch_is_problem": "{entity_name} signale un problème",
            "watch_is_ok": "{entity_name} est OK",
        },
        "action_type": {
            "check_now": "Vérifier maintenant",
            "pause": "Mettre la supervision en pause",
            "resume": "Reprendre la supervision",
            "acknowledge": "Acquitter l'incident ouvert",
            "start_maintenance": "Démarrer une maintenance",
        },
        "extra_fields": {
            "days": "Jours",
            "percent": "Pourcentage",
            "duration": "Durée",
            "for": "Pendant au moins",
        },
        "extra_fields_descriptions": {
            "days": "Nombre maximal de jours restants (14 = deux semaines ou moins).",
            "percent": "Taux d'utilisation du disque du serveur à dépasser.",
            "duration": "Durée de la fenêtre de maintenance, en minutes. Les alertes sont mises en sourdine pendant ce temps.",
            "for": "Ne se déclenche que si l'état persiste pendant au moins cette durée.",
        },
    },
    "exceptions": {
        "automation_device_missing": {
            "message": "L'appareil WatchFor {device_id} n'existe plus ou n'est pas encore chargé."
        },
        "automation_entity_missing": {
            "message": "L'appareil WatchFor {device_id} n'a pas d'entité « {key} » activée ; activez-la dans les entités de l'appareil."
        },
        "admin_required": {
            "message": "Seul un administrateur de Home Assistant peut modifier les moniteurs WatchFor."
        },
        "auth_failed": {
            "message": "WatchFor a refusé la clé, ou la connexion a expiré."
        },
        "organization_gone": {
            "message": "Votre compte WatchFor n'a plus accès à cette organisation."
        },
        "rate_limited": {
            "message": "WatchFor a demandé à Home Assistant de ralentir ; nouvelle tentative plus tard."
        },
        "update_failed": {
            "message": "Impossible de lire les données de WatchFor : {error}"
        },
        "cannot_connect": {"message": "Impossible de joindre WatchFor : {error}"},
        "action_failed": {
            "message": "WatchFor n'a pas pu effectuer cette action : {error}"
        },
        "forbidden": {
            "message": "Refusé par WatchFor (la clé doit avoir un accès en écriture, ou une limite de l'offre est atteinte) : {error}"
        },
        "conflict": {"message": "Impossible pour le moment : {error}"},
        "entry_not_found": {
            "message": "Cette organisation WatchFor n'est pas configurée dans Home Assistant."
        },
        "entry_not_loaded": {"message": "WatchFor n'est pas connecté pour le moment."},
        "entry_ambiguous": {
            "message": "Plusieurs organisations WatchFor sont connectées ; choisissez-en une."
        },
        "not_a_monitor": {
            "message": "L'appareil {device_id} n'est pas un moniteur WatchFor."
        },
        "monitor_required": {
            "message": "Choisissez un moniteur (appareil) ou indiquez un ID de moniteur."
        },
        "incident_required": {
            "message": "Indiquez un ID d'incident ou choisissez le moniteur concerné par l'incident."
        },
        "no_open_incident": {"message": "Ce moniteur n'a pas d'incident ouvert."},
    },
    "issues": {
        "too_many_monitors": {
            "title": "{limit} moniteurs WatchFor affichés sur {total}",
            "description": "{organization} compte {total} moniteurs ; Home Assistant affiche les {limit} premiers pour rester léger. Choisissez-en moins dans WatchFor → Configurer → Moniteurs affichés dans Home Assistant (par exemple uniquement les moniteurs avec le tag home-assistant).",
        },
        "plan_limit": {
            "title": "Limite de l'offre WatchFor atteinte",
            "description": "WatchFor n'a pas pu créer de moniteur pour {organization} : {error}\n\nSupprimez une surveillance dans Configurer ou passez à une offre WatchFor supérieure ; Home Assistant réessaie au prochain redémarrage ou rechargement.",
        },
        "watch_entities_missing": {
            "title": "« {watch} » surveille des entités qui n'existent plus",
            "description": "La surveillance « {watch} » cite {count} entités que Home Assistant n'a plus : {entities}. Elles ont été supprimées ou renommées, donc rien ne les vérifie. La surveillance continue de juger les entités restantes ; s'il n'en reste aucune, elle signale un problème à WatchFor.\n\nOuvrez *Paramètres › Appareils et services › WatchFor › Configurer › Modifier ou supprimer des surveillances* et choisissez à nouveau les entités.",
        },
        "heartbeat_failed": {
            "title": "Le moniteur WatchFor n'a pas pu être créé",
            "description": "La création d'un moniteur pour {organization} a échoué : {error}\n\nRechargez l'intégration pour réessayer.",
        },
        "heartbeat_missing": {
            "title": "Le moniteur WatchFor de « {watch} » a été supprimé",
            "fix_flow": {
                "step": {
                    "confirm": {
                        "title": "Le recréer ?",
                        "description": "Le moniteur WatchFor associé à « {watch} » n'existe plus, cette surveillance ne peut donc plus alerter. En créer un nouveau ?",
                    }
                },
                "abort": {
                    "failed": "Impossible de le créer : {error}",
                    "reports_through_home": "Rien à faire : « {watch} » passe maintenant par la maison dans WatchFor, l'ancien moniteur n'est plus utile.",
                },
            },
        },
        "entry_down": {
            "title": "{name} ne démarre pas : {devices} sans connexion",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} ne démarre pas",
                        "description": "{name} ne démarre plus {since}, {counted}. Si vous avez retiré cet appareil, supprimez son entrée dans **Paramètres › Appareils et services** ([ouvrir {integration}]({entry_url})) et l'alerte se ferme. S'il doit fonctionner, vérifiez qu'il est alimenté et en ligne.\n\nOu arrêtez ici de le surveiller : seuls ses appareils sont exclus (annulable dans Configurer › Paramètres avancés › Ignorer ces appareils).",
                        "menu_options": {
                            "stop_watching": "Ne plus surveiller {name}",
                        },
                    }
                },
                "abort": {"failed": "Impossible d'appliquer ce choix : {error}"},
            },
        },
        "matter_down": {
            "title": "{name} hors ligne : {devices} sans connexion",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} hors ligne",
                        "description": "{name} ne joint plus le Matter Server {since}, {counted}. Vérifiez que l'app Matter Server (Paramètres › Applications) ou votre propre serveur Matter fonctionne. Dès qu'il fonctionne, Home Assistant se reconnecte tout seul dans les 10 minutes ; rechargez {name} dans **Paramètres › Appareils et services** ([l'ouvrir]({entry_url})) pour vous reconnecter tout de suite.\n\nOu arrêtez ici de surveiller ses appareils (annulable dans Configurer).",
                        "menu_options": {
                            "stop_watching": "Ne plus surveiller les appareils de {name}",
                        },
                    }
                },
                "abort": {"failed": "Impossible d'appliquer ce choix : {error}"},
            },
        },
        "zwave_down": {
            "title": "{name} hors ligne : {devices} sans connexion",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} hors ligne",
                        "description": "{name} ne joint plus Z-Wave JS {since}, {counted}. Vérifiez que l'app Z-Wave JS (Paramètres › Applications) ou votre propre serveur Z-Wave JS fonctionne et que la clé Z-Wave est branchée. Dès qu'il fonctionne, Home Assistant se reconnecte tout seul dans les 10 minutes ; rechargez {name} dans **Paramètres › Appareils et services** ([l'ouvrir]({entry_url})) pour vous reconnecter tout de suite.\n\nOu arrêtez ici de surveiller ses appareils (annulable dans Configurer).",
                        "menu_options": {
                            "stop_watching": "Ne plus surveiller les appareils de {name}",
                        },
                    }
                },
                "abort": {"failed": "Impossible d'appliquer ce choix : {error}"},
            },
        },
        "integration_down": {
            "title": "{name} ne fonctionne pas : {devices} sans connexion",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} ne fonctionne pas",
                        "description": "{name} ne démarre plus {since}, {counted}. {moved} (par exemple Zigbee2MQTT), désactivez ou supprimez {name} dans **Paramètres › Appareils et services** ([l'ouvrir]({entry_url})) et l'alerte se ferme. Si {name} doit fonctionner, consultez ses journaux.\n\nOu arrêtez ici de surveiller ses appareils (annulable dans Configurer).",
                        "menu_options": {
                            "stop_watching": "Ne plus surveiller les appareils de {name}",
                        },
                    }
                },
                "abort": {"failed": "Impossible d'appliquer ce choix : {error}"},
            },
        },
        "abandoned_integration": {
            "title": "Si vous n'utilisez plus {name}, arrêtez de la surveiller",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "Si vous n'utilisez plus {name}…",
                        "description": "Cela fait plus de 6 heures{since} que {count} appareils de {name} sont hors ligne. Si vous n'utilisez plus {name} — par exemple après être passé de ZHA à Zigbee2MQTT —, WatchFor peut arrêter de la surveiller. S'il s'agit d'une panne, continuez à la surveiller.\n\nSupprimer ou désactiver {name} dans Home Assistant ([l'ouvrir](/config/integrations/integration/{domain})) règle aussi ce problème. WatchFor ne supprime ni ne désactive jamais une autre intégration.",
                        "menu_options": {
                            "stop_watching": "Ne plus surveiller {name} (appareils et batteries)",
                            "keep_watching": "Continuer à surveiller {name} (ne plus demander)",
                        },
                    }
                },
                "abort": {"failed": "Impossible d'appliquer ce choix : {error}"},
            },
        },
    },
    "services": {
        "acknowledge_incident": {
            "name": "Acquitter un incident",
            "description": "Acquitte un incident WatchFor ouvert pour arrêter l'escalade.",
            "fields": {
                "incident_id": incident_field,
                "device_id": device_field,
                **entry_fields,
            },
        },
        "resolve_incident": {
            "name": "Résoudre un incident",
            "description": "Résout un incident WatchFor.",
            "fields": {
                "incident_id": incident_field,
                "device_id": device_field,
                **entry_fields,
            },
        },
        "pause_monitor": {
            "name": "Mettre un moniteur en pause",
            "description": "Met en pause un moniteur WatchFor (ferme ses incidents ouverts).",
            "fields": {
                "device_id": device_field,
                "monitor_id": monitor_id_field,
                **entry_fields,
            },
        },
        "resume_monitor": {
            "name": "Réactiver un moniteur",
            "description": "Réactive un moniteur WatchFor en pause et lance une vérification.",
            "fields": {
                "device_id": device_field,
                "monitor_id": monitor_id_field,
                **entry_fields,
            },
        },
        "check_now": {
            "name": "Vérifier maintenant",
            "description": "Lance immédiatement une vérification d'un moniteur WatchFor.",
            "fields": {
                "device_id": device_field,
                "monitor_id": monitor_id_field,
                **entry_fields,
            },
        },
        "start_maintenance": {
            "name": "Démarrer une maintenance",
            "description": "Met les alertes WatchFor en sourdine pendant un moment, par exemple pendant que vous travaillez sur le réseau.",
            "fields": {
                "duration": {
                    "name": "Durée",
                    "description": "En minutes (de 5 à 43 200).",
                },
                "name": {"name": "Nom", "description": "Affiché dans WatchFor."},
                "device_id": {
                    "name": "Moniteurs",
                    "description": "Laissez vide pour tous les moniteurs affichés dans Home Assistant.",
                },
                **entry_fields,
            },
        },
        "complete_maintenance": {
            "name": "Terminer la maintenance",
            "description": "Termine maintenant la maintenance démarrée depuis Home Assistant.",
            "fields": {
                "window_id": {
                    "name": "ID de la fenêtre de maintenance",
                    "description": "Laissez vide pour terminer toutes les maintenances démarrées depuis ce Home Assistant.",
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
        "title": "« {name} » n'est plus dans Home Assistant",
        "description": "« {watch} » surveillait **{name}** (`{entity_id}`). Ce capteur a été supprimé, renommé ou réappairé, WatchFor a donc cessé de le vérifier.\n\nQue doit faire la surveillance ?",
        "menu_options": {
            "use_suggestion": "Utiliser {suggestion} à la place",
            "replace": "Le remplacer par un autre capteur…",
            "remove": "Le retirer de cette surveillance",
            "wait": "Attendre un capteur",
        },
        "menu_option_descriptions": {
            "use_suggestion": "{suggestion_id} semble être le même capteur, réappairé ou ajouté récemment.",
            "replace": "Choisissez le capteur qui prend sa place.",
            "remove": "La surveillance continue de vérifier ses autres capteurs. S'il n'en reste aucun, elle en attend un.",
            "wait": "La surveillance reste silencieuse jusqu'à ce qu'un nouveau capteur soit choisi ou que le même revienne. Son moniteur WatchFor est mis en pause, son historique conservé.",
        },
    },
    "replace": {
        "title": "Remplacer « {name} »",
        "description": "Choisissez le capteur que « {watch} » surveillera à la place de {name}. Les capteurs du même type sont proposés ; le plus proche est déjà sélectionné.",
        "data": {"replacement": "Nouveau capteur"},
    },
}
sensor_aborts = {
    "nothing_gone": "Rien à corriger : les capteurs sont revenus, ou la surveillance a changé.",
    "failed": "Impossible de modifier la surveillance : {error}",
}
z2m_flow = {
    "step": {
        "init": {
            "title": "Activer la disponibilité dans Zigbee2MQTT ?",
            "description": "Zigbee2MQTT ne signale pas quand un capteur sur pile se tait : un détecteur de fuite à plat semblerait donc toujours OK. {count} de vos capteurs en dépendent.\n\nActiver la disponibilité ?",
            "menu_options": {
                "turn_on": "Activer",
                "in_z2m": "Je le ferai dans Zigbee2MQTT",
                "not_now": "Pas maintenant",
            },
        },
        "turn_on": {
            "title": "Activer la disponibilité",
            "description": "WatchFor demande à Zigbee2MQTT d'activer la disponibilité. Un appareil qui ne donne plus de nouvelles apparaît alors comme indisponible, et vos surveillances le remarquent.\n\n- Les appareils sur pile qui se manifestent rarement peuvent apparaître hors ligne au bout d'environ {hours} heures. Vous pouvez changer ce délai dans Zigbee2MQTT (Paramètres › Disponibilité).\n- Zigbee2MQTT doit redémarrer pour que cela prenne effet.",
        },
        "restart": {
            "title": "Redémarrer Zigbee2MQTT ?",
            "description": "Zigbee2MQTT doit redémarrer pour que la disponibilité prenne effet (environ 30 s sans Zigbee). WatchFor considère ce redémarrage comme planifié : ni alerte, ni annonce.",
            "menu_options": {
                "restart_now": "Redémarrer maintenant",
                "later": "Plus tard",
            },
        },
    },
    "abort": {
        "z2m_unknown": "Zigbee2MQTT n'est pas joignable depuis Home Assistant pour le moment. Réessayez une fois qu'il fonctionne.",
        "z2m_failed": "Zigbee2MQTT ne l'a pas accepté : {error}",
        "z2m_restart_later": "La disponibilité est activée et prendra effet au redémarrage de Zigbee2MQTT.",
        "z2m_in_z2m": "Ouvrez Zigbee2MQTT ([{url}]({url})) › Paramètres › Disponibilité, et activez-la. Ce message disparaît une fois l'option activée.",
        "z2m_in_z2m_no_link": "Ouvrez Zigbee2MQTT › Paramètres › Disponibilité, et activez-la. Ce message disparaît une fois l'option activée.",
        "z2m_not_now": "D'accord, pas maintenant. WatchFor ne vous le proposera plus.",
    },
}

S["options"]["step"]["init"]["menu_options"]["gone"] = (
    "Quand des capteurs disparaissent"
)
S["options"]["step"]["init"]["menu_option_descriptions"]["gone"] = (
    "Ce que fait une surveillance quand un capteur est supprimé, renommé ou réappairé."
)
S["options"]["step"]["gone"] = {
    "title": "Quand des capteurs disparaissent",
    "description": "Un capteur peut quitter Home Assistant : un appareil retiré, une intégration remplacée (ZHA → Zigbee2MQTT), une entité renommée. Un capteur renommé est suivi automatiquement ; pour les autres cas, choisissez ici.\n\nUn incident fonctionne comme une tâche : il reste ouvert jusqu'à ce que vous remplaciez le capteur, le retiriez de la surveillance ou laissiez la surveillance attendre un capteur. Le résoudre dans WatchFor revient à choisir « Attendre un capteur » : la surveillance attend alors sans bruit, avec son moniteur WatchFor en pause. Avec « Notification Home Assistant uniquement », la surveillance attend un capteur tout de suite, et Corrections vous demande quoi faire.",
    "data": {
        "gone_all": "Tous les capteurs d'une surveillance ont disparu",
        "gone_some": "Certains capteurs d'une surveillance ont disparu",
        "gone_new_sensor": "Une surveillance en attente retrouve le même capteur",
    },
    "data_description": {
        "gone_all": "La surveillance ne protège plus rien tant que vous n'agissez pas. Un incident de niveau avertissement est visible dans WatchFor et ne compte pas dans la disponibilité ; un capteur retiré n'est jamais annoncé sur une enceinte.",
        "gone_some": "La surveillance continue de vérifier les autres.",
        "gone_new_sensor": "Le même appareil réappairé (même adresse Zigbee ou réseau).",
    },
}
S["options"]["step"]["watch_details"]["data"]["gone_action"] = (
    "Si tous les capteurs de cette surveillance ont disparu"
)
S["options"]["step"]["watch_details"]["data_description"]["gone_action"] = (
    "Par exemple « Incident critique » pour votre unique détecteur de fumée."
)
S["options"]["step"].update(sensor_steps)
S["options"]["abort"].update(sensor_aborts)
S["selector"]["watch_action"]["options"]["fix_sensors"] = (
    "Corriger les capteurs manquants"
)
S["selector"]["gone_all"] = {
    "options": {
        "critical": "Incident critique",
        "warning": "Incident d'avertissement",
        "notify": "Notification Home Assistant uniquement",
    }
}
S["selector"]["gone_some"] = {
    "options": {
        "notice": "Un message sur la surveillance et dans Corrections",
        "warning": "Incident d'avertissement",
    }
}
S["selector"]["gone_new_sensor"] = {
    "options": {"ask": "Me demander", "auto": "L'utiliser automatiquement"}
}
S["selector"]["gone_action"] = {
    "options": {
        "default": "Comme réglé dans « Quand des capteurs disparaissent »",
        "critical": "Incident critique",
        "warning": "Incident d'avertissement",
        "notify": "Notification Home Assistant uniquement",
    }
}
S["issues"]["heartbeat_missing"]["fix_flow"]["step"]["init"] = {
    "title": "Le moniteur WatchFor de « {watch} » a été supprimé",
    "description": "Le moniteur WatchFor associé à « {watch} » n'existe plus, cette surveillance ne peut donc plus alerter.",
    "menu_options": {
        "confirm": "Recréer le moniteur",
        "remove_watch": "Supprimer la surveillance",
    },
}
S["issues"]["watch_sensors_gone"] = {
    "title": "{watch} : « {entities} » n'est plus dans Home Assistant",
    "fix_flow": {"step": dict(sensor_steps), "abort": dict(sensor_aborts)},
}
S["issues"]["watch_sensors_gone_many"] = {
    "title": "{watch} : {count} capteurs ne sont plus dans Home Assistant",
    "fix_flow": {"step": dict(sensor_steps), "abort": dict(sensor_aborts)},
}
S["issues"]["watch_waiting"] = {
    "title": "{watch} attend un capteur",
    "fix_flow": {
        "step": {
            "init": {
                "title": "{watch} attend un capteur",
                "description": "Tous les capteurs de la surveillance « {watch} » ont quitté Home Assistant : elle attend donc un capteur. Rien n'est vérifié, son moniteur WatchFor est en pause et son historique conservé.",
                "menu_options": {
                    "pick": "Choisir un capteur…",
                    "keep_waiting": "Continuer d'attendre (plus de rappels)",
                    "remove_delete": S["selector"]["watch_action"]["options"][
                        "remove_delete"
                    ],
                    "remove_pause": S["selector"]["watch_action"]["options"][
                        "remove_pause"
                    ],
                },
                "menu_option_descriptions": {
                    "pick": "La surveillance le vérifie désormais ; son moniteur WatchFor reprend.",
                    "keep_waiting": "Si vous appairez un nouveau capteur plus tard.",
                },
            },
            "pick": {
                "title": "Choisir un capteur pour {watch}",
                "description": "Les capteurs du même type sont proposés.",
                "data": {"replacement": "Capteur"},
            },
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["sensors_moved"] = {
    "title": "{count} capteurs de {from} ont disparu. Déplacés vers {to} ?",
    "fix_flow": {
        "step": {
            "init": {
                "title": "{count} capteurs de {from} ont disparu",
                "description": "Il semble que vous les ayez déplacés vers {to}. WatchFor a trouvé le même appareil pour {matched} d'entre eux :\n\n{rows}\n\nUtilisez ces correspondances, passez-les en revue un par un, ou laissez les surveillances attendre des capteurs.",
                "menu_options": {
                    "use_matches": "Utiliser les correspondances (les autres attendent)",
                    "one_by_one": "Un par un…",
                    "wait_all": "Attendre des capteurs",
                },
            },
            **sensor_steps,
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["new_sensor"] = {
    "title": "« {watch} » peut utiliser {new} au lieu de {old}",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Utiliser le nouveau capteur ?",
                "description": "`{entity_id}` semble être le même appareil que celui qu'attend la surveillance. L'utiliser ? La surveillance commence à le vérifier et son moniteur WatchFor reprend.",
            }
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["sensor_back"] = {
    "title": "« {watch} » : {old} est de retour dans Home Assistant",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Vérifier à nouveau {old} ?",
                "description": "`{entity_id}` est précisément le capteur qu'attend la surveillance, de retour dans Home Assistant. Le vérifier à nouveau ? La surveillance recommence à le vérifier et son moniteur WatchFor reprend.",
            }
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["z2m_availability"] = {
    "title": "Zigbee2MQTT ne signale pas quand un capteur sur pile se tait",
    "fix_flow": z2m_flow,
}
S["issues"]["z2m_restart"] = {
    "title": "Zigbee2MQTT doit redémarrer pour que la disponibilité prenne effet",
    "fix_flow": z2m_flow,
}


# ---- 0.6.0: one home, one channel (onboarding, battery levels, homes) ----
S["config"]["step"]["watched"] = {
    "title": "Presque terminé",
    "description": "{headline} Ce qui est surveillé :\n{watched}\n\n{recipient}\n\n{result}\n\nTout ce qui suit est facultatif ; vous pourrez le modifier plus tard dans WatchFor.",
    "menu_options": {
        "test_alert": "M'envoyer une alerte de test",
        "telegram": "Recevoir les alertes dans Telegram",
        "app": "Recevoir les alertes dans l'app WatchFor",
        "email": "Recevoir les alertes par e-mail",
        "finish": "Terminer la configuration",
    },
    "menu_option_descriptions": {
        "test_alert": "Elle part tout de suite, exactement comme une vraie alerte.",
        "telegram": "Ouvre le bot WatchFor : appuyez sur Démarrer, puis revenez.",
        "app": "Des alertes push sur votre téléphone.",
        "email": "À l'adresse e-mail de votre compte WatchFor.",
        "finish": "La maison apparaît dans WatchFor en quelques secondes.",
    },
}
S["config"]["step"]["app"] = {
    "title": "App WatchFor",
    "description": "1. Installez l'app : [Google Play]({play_url}){qr}\n\nConnectez-vous avec votre compte WatchFor ; les alertes de cette maison arrivent alors en notifications push. Appuyez sur **Valider** pour revenir.",
}
S["config"]["progress"]["telegram"] = (
    "Ouvrez [le bot WatchFor dans Telegram]({link}) sur votre téléphone ou votre ordinateur et appuyez sur **Démarrer**. Cette fenêtre passe à la suite d'elle-même dès que Telegram est connecté (jusqu'à 5 minutes)."
)
S["config"]["create_entry"]["created_home_more"] = (
    "WatchFor surveille maintenant **{home}** comme une seule maison : une connexion et un rapport pour toutes les surveillances. [Ouvrir la maison dans WatchFor]({home_url}).\n\nAussi créé :\n{created}\n\nLes alertes sont envoyées par WatchFor lui-même : elles arrivent même quand le courant ou Internet tombe à la maison. [Ce qui quitte votre maison]({privacy_url}).\n\nSi Home Assistant vous demande maintenant de nommer des appareils et de choisir des pièces, appuyez simplement sur **Passer et terminer**."
)
S["config"]["create_entry"]["created_home"] = (
    "WatchFor surveille maintenant **{home}** comme une seule maison : une connexion et un rapport pour toutes les surveillances. [Ouvrir la maison dans WatchFor]({home_url}).\n\nLes alertes sont envoyées par WatchFor lui-même : elles arrivent même quand le courant ou Internet tombe à la maison. [Ce qui quitte votre maison]({privacy_url}).\n\nSi Home Assistant vous demande maintenant de nommer des appareils et de choisir des pièces, appuyez simplement sur **Passer et terminer**."
)
S["config"]["step"]["telegram"] = {"title": "Connecter Telegram"}
S["options"]["step"]["advanced"]["data"]["battery_critical"] = "Seuil de pile critique"
S["options"]["step"]["advanced"]["data"]["battery_critical_safety"] = (
    "Seuil critique des capteurs de sécurité"
)
S["options"]["step"]["advanced"]["data_description"]["battery_threshold"] = (
    "Une pile à ce niveau ou en dessous est considérée comme faible."
)
S["options"]["step"]["advanced"]["data_description"]["battery_critical"] = (
    "Une pile à ce niveau ou en dessous est critique : WatchFor vous prévient tout de suite. Il ne peut pas dépasser le seuil de pile faible."
)
S["options"]["step"]["advanced"]["data_description"]["battery_critical_safety"] = (
    "La même chose pour les piles des capteurs de fuite, de fumée, de gaz et de porte couverts par une surveillance de sécurité : ils préviennent plus tôt."
)
S["options"]["error"]["critical_above_low"] = (
    "Un seuil critique ne peut pas dépasser le seuil de pile faible."
)
S["options"]["error"]["safety_below_critical"] = (
    "Le seuil des capteurs de sécurité ne peut pas être inférieur au seuil critique."
)
S["options"]["step"]["advanced"]["description"] = "{home_note}"
S["options"]["step"]["gone"]["description"] += "\n\n{home_note}"
S["options"]["step"]["gone"]["data"]["new_safety_sensor"] = (
    "Un nouveau capteur de fuite, de fumée ou de porte est appairé"
)
S["options"]["step"]["gone"]["data_description"]["new_safety_sensor"] = (
    "L'ajouter tout seul à la surveillance de sécurité de son type, ou demander d'abord dans Réparations."
)
S["selector"]["new_safety_sensor"] = {
    "options": {"auto": "L'ajouter automatiquement", "ask": "Me demander d'abord"}
}
S["config"]["step"]["privacy"] = {
    "title": "Les noms des capteurs dans WatchFor ?",
    "description": "WatchFor doit savoir quand quelque chose ne va pas. Il n’a pas besoin de savoir comment s’appellent vos capteurs. Choisissez ce que contiennent les rapports envoyés à WatchFor ([ce qui quitte votre maison]({privacy_url})).\n\nEn mode privé, une alerte dit « Fuite d'eau · 1 sensor reports a problem », et vous ouvrez Home Assistant pour voir lequel. Vous pourrez changer cela plus tard dans Configurer › Paramètres avancés.",
    "menu_options": {
        "share_names": "Envoyer les noms des capteurs (alertes plus utiles)",
        "private_names": "Privé : les noms restent dans Home Assistant",
    },
    "menu_option_descriptions": {
        "share_names": "Les alertes nomment le capteur, la pièce et le niveau de pile : « Fuite cuisine : mouillé ».",
        "private_names": "Seuls les problèmes et les nombres quittent votre maison. Vos propres surveillances s’appellent « Watch 1 », « Watch 2 »…",
    },
}
S["options"]["step"]["advanced"]["data"]["private_mode"] = (
    "Mode privé : les noms restent dans Home Assistant"
)
S["options"]["step"]["advanced"]["data_description"]["private_mode"] = (
    "Les rapports n’envoient que les problèmes et les nombres : aucun nom de capteur, d’appareil ou de pièce, aucun ID d’entité, aucun pourcentage de pile, et vos propres surveillances s’appellent « Watch 1 », « Watch 2 »… Une alerte dit alors « Fuite d'eau · 1 sensor reports a problem », et vous ouvrez Home Assistant pour voir lequel."
)
S["issues"]["home_waiting_for_slot"] = {
    "title": "Votre maison WatchFor attend une place libre",
    "description": "L'offre WatchFor de {organization} n'a plus de place libre pour une maison : WatchFor ne surveille donc pas encore cette maison comme une seule maison. Les surveillances qui avaient déjà leur propre moniteur WatchFor le gardent d'ici là. Libérez une place ou changez d'offre ; Home Assistant bascule tout seul.",
}
S["issues"]["home_claim_blocked"] = {
    "title": "WatchFor n'a pas encore pu regrouper les surveillances de cette maison",
    "description": "{reason}\n\nWatchFor n'a rien changé : chaque surveillance garde son propre moniteur WatchFor et alerte comme avant. Vérifiez vos maisons dans WatchFor ({url}) ; Home Assistant réessaie toutes les quelques heures.",
}
S["issues"]["home_unmerged"] = {
    "title": "Cette maison n'est plus une seule maison dans WatchFor",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Regrouper à nouveau les surveillances en une seule maison ?",
                "description": "La maison de {organization} n'est plus dans WatchFor : elle a été redivisée en moniteurs par surveillance, ou supprimée. Redivisée, chaque surveillance rend compte de nouveau à son propre moniteur WatchFor. Supprimée, rien ne surveille cette maison de l'extérieur tant que vous ne regroupez pas les surveillances. Validez pour en refaire une seule maison, ou ignorez ceci pour tout laisser tel quel.",
            }
        },
        "abort": {"failed": "Impossible : {error}"},
    },
}
S["config"]["step"]["package"]["description"] = "\n".join(
    "{plan_line}" if "{free_slots}" in _line else _line
    for _line in S["config"]["step"]["package"]["description"].split("\n")
)
S["config"]["step"]["package"]["data_description"]["device_health"] = (
    "Alerte quand des appareils se déconnectent (indisponibles pendant 15 min) ou qu'une batterie est à 20 % ou moins."
)
S["config"]["step"]["package"]["data_description"]["suggestions"] = (
    "Des surveillances prêtes à l'emploi pour les capteurs trouvés."
)
S["config"]["create_entry"]["created_waiting"] = (
    "Toutes les maisons de votre offre sont utilisées : pour l'instant, chaque surveillance a donc son propre moniteur WatchFor, comme avant :\n{created}\n\nDès qu'une maison se libère (supprimez-en une dans WatchFor › Maisons ou passez à une offre supérieure), elles deviennent une seule maison d'elles-mêmes. D'ici là, une note dans Paramètres › Réparations le rappelle. [Ce qui quitte votre maison]({privacy_url}).\n\nSi Home Assistant vous demande maintenant de nommer des appareils et de choisir des pièces, vous pouvez simplement cliquer sur **Ignorer et terminer**."
)
S["config"]["create_entry"]["created_home_paused"] = (
    "**{home}** est dans WatchFor, mais la maison y est **en pause** : aucune alerte ne part tant que vous ne la reprenez pas ([ouvrir la maison]({home_url})). D'ici là, Paramètres › Réparations vous le rappelle.\n\n[Ce qui quitte votre maison]({privacy_url}).\n\nSi Home Assistant vous demande maintenant de nommer des appareils et de choisir des pièces, vous pouvez simplement cliquer sur **Ignorer et terminer**."
)
S["config"]["error"]["homes_busy"] = (
    "WatchFor est occupé pour le moment (trop de requêtes). Patientez un instant et cliquez de nouveau sur Valider : rien n'a été configuré deux fois."
)
S["issues"]["home_paused"] = {
    "title": "Votre maison WatchFor est en pause",
    "description": "La maison de {organization} est en pause dans WatchFor : aucune alerte n'est envoyée pour elle, même si Home Assistant se déconnecte. Home Assistant continue d'envoyer ses rapports. Reprenez-la dans WatchFor ([ouvrir la maison]({url})) ; son historique et ses réglages sont conservés.",
}
S["issues"]["home_too_many_checks"] = {
    "title": "Plus de 64 vérifications pour une maison",
    "description": "Une maison WatchFor transmet au plus {limit} vérifications, et celle-ci en a {count}. Les {limit} premières vont dans le rapport de la maison ; les {left} autres gardent leur propre moniteur WatchFor si elles en avaient un, et sinon ne sont pas surveillées de l'extérieur. Retirez quelques surveillances via Configurer pour tout faire entrer dans la maison.",
}
S["issues"]["new_safety_sensor"] = {
    "title": "Nouveau capteur {sensor} : le surveiller dans « {watch} » ?",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Surveiller {sensor} ?",
                "description": "`{entity_id}` vient d'être appairé et ressemble aux capteurs de la surveillance de sécurité « {watch} ». Validez pour l'y ajouter, ou ignorez ceci pour le laisser de côté.",
            }
        },
        "abort": {
            "failed": "Impossible : {error}",
            "nothing_new": "Ce capteur ou cette surveillance n'existe plus.",
        },
    },
}

# 0.6.7: Repairs notes when WatchFor's answer or address can't be used.
S["issues"]["metrics_unavailable"] = {
    "title": "Les chiffres de disponibilité de WatchFor ne peuvent pas être lus",
    "description": (
        "Home Assistant n'a pas pu lire dans WatchFor les chiffres de disponibilité, de temps de réponse et d'expiration de {organization} : {error}\n\nTout le reste continue de fonctionner, et ces chiffres restent tels qu'ils ont été lus la dernière fois. Home Assistant réessaie toutes les 5 minutes ; cette note disparaît quand cela fonctionne."
    ),
}
S["issues"]["ping_refused"] = {
    "title": "Home Assistant n'envoie plus de signal de vie à WatchFor",
    "description": (
        "WatchFor a donné à {organization} une adresse de signal de vie qui n'est pas sur le serveur WatchFor avec lequel cette intégration est configurée ({server}) : Home Assistant n'y a donc rien envoyé. Tant que ce n'est pas corrigé, WatchFor ne reçoit ni signal de vie ni rapport de cette maison et peut alerter qu'elle est hors ligne.\n\nSi {server} est le bon serveur, supprimez l'intégration WatchFor et ajoutez-la de nouveau pour que WatchFor donne une nouvelle adresse. Cette note disparaît dès qu'un signal de vie part."
    ),
}
S["issues"]["screenshot_refused"] = {
    "title": "Une capture d'écran de WatchFor n'a pas été chargée",
    "description": (
        "WatchFor a donné à Home Assistant un lien de capture d'écran pour {monitor} qui n'est pas sur le stockage de WatchFor ({host}) : Home Assistant ne l'a donc pas ouvert et continue d'afficher la dernière capture. Cette note disparaît dès qu'une capture se charge."
    ),
}
# 0.7: the sensors of the machine Home Assistant runs on.
S["entity"]["sensor"].update(
    {
        "host_cpu": {"name": "Processeur"},
        "host_memory": {"name": "Mémoire"},
        "host_disk": {"name": "Disque"},
        "host_disk_free": {"name": "Espace disque libre"},
        "host_database": {"name": "Taille de la base de données"},
    }
)

# 0.7.0: one mode. Home Assistant connects to WatchFor only as a home: no
# monitor per watch, no claim, nothing deleted or re-created per watch.
S["config"]["step"]["api_key"]["description"] = (
    "Créez une clé dans WatchFor : [Settings → API keys]({keys_url}). {scopes}\n\nPas de compte WatchFor ? [Créez-en un gratuitement]({signup_url})."
)
S["config"]["step"]["access"] = {
    "title": "Que peut modifier Home Assistant dans WatchFor ?",
    "description": "Vous pourrez le changer plus tard dans Configurer (en vous reconnectant).",
    "menu_options": {
        "access_write": "Lecture + écriture (recommandé)",
        "access_home_only": "Lecture + cette maison seulement",
        "access_read": "Lecture seule",
    },
    "menu_option_descriptions": {
        "access_write": "Cette maison, vos moniteurs, les incidents et la maintenance : acquitter et mettre en pause depuis Home Assistant.",
        "access_home_only": "Accès minimal : Home Assistant ne modifie que cette maison. Acquittez les incidents et mettez les moniteurs en pause dans WatchFor.",
        "access_read": "Vos moniteurs dans Home Assistant, mais pas de maison dans WatchFor : rien ne surveille cette maison de l'extérieur.",
    },
}
S["config"]["error"].pop("plan_limit")
for _key in ("created", "created_partial", "created_waiting"):
    S["config"]["create_entry"].pop(_key)
S["config"]["create_entry"]["created_no_home"] = (
    "WatchFor Homes n'est pas encore disponible pour votre organisation : WatchFor ne surveille donc pas encore cette maison de l'extérieur. Vos surveillances sont vérifiées dans Home Assistant, et une note dans Paramètres › Réparations vous prévient quand cela change ; Home Assistant interroge WatchFor une fois par jour.\n\nÉgalement créé :\n{created}\n\n[Ouvrir WatchFor]({dashboard_url}). [Ce qui quitte votre maison]({privacy_url}).\n\nSi Home Assistant vous demande maintenant de nommer des appareils et de choisir des pièces, vous pouvez simplement cliquer sur **Ignorer et terminer**."
)
S["config"]["create_entry"]["created_read_only"] = (
    "Vos moniteurs WatchFor sont maintenant dans Home Assistant. Avec une connexion en lecture seule, WatchFor ne surveille pas cette maison de l'extérieur.\n\n[Ouvrir WatchFor]({dashboard_url}). [Ce qui quitte votre maison]({privacy_url}).\n\nSi Home Assistant vous demande maintenant de nommer des appareils et de choisir des pièces, vous pouvez simplement cliquer sur **Ignorer et terminer**."
)
S["config"]["step"]["reauth_confirm"]["description"] = (
    "La connexion WatchFor de {organization} a expiré. Reconnectez-vous pour que les moniteurs restent à jour dans Home Assistant. (Entre-temps, Home Assistant a continué de faire ses rapports à WatchFor.)"
)
S["options"]["step"]["watch_confirm"]["description"] = (
    "**{preview}**\n\nCette surveillance couvre actuellement {count}. L'enregistrement l'ajoute aux vérifications de cette maison dans WatchFor."
)
S["options"]["step"]["watch_confirm_private"]["description"] = (
    "**{preview}**\n\nCette surveillance couvre actuellement {count}. L'enregistrement l'ajoute aux vérifications de cette maison dans WatchFor.\n\n🔒 Cette surveillance inclut une personne, un téléphone ou un capteur de localisation. WatchFor apprend seulement que la condition est remplie — jamais où se trouve quelqu'un."
)
S["options"]["step"]["presets"]["data"].pop("remove_mode")
S["options"]["step"]["presets"]["data_description"].pop("remove_mode")
for _key in ("silence_minutes",):
    S["options"]["step"]["advanced"]["data"].pop(_key)
    S["options"]["step"]["advanced"]["data_description"].pop(_key)
S["options"]["step"]["advanced"]["data_description"]["extra_tags"] = (
    "Ajoutés aux vérifications depuis l'extérieur créées par ce Home Assistant, par exemple pour regrouper plusieurs maisons."
)
S["options"]["step"]["advanced"]["data_description"]["remove_mode"] = (
    "Ce qu'il advient de cette maison et des vérifications depuis l'extérieur dans WatchFor."
)
S["options"]["step"]["gone"]["description"] = (
    "Un capteur peut quitter Home Assistant : un appareil retiré, une intégration remplacée (ZHA → Zigbee2MQTT), une entité renommée. Un capteur renommé est suivi automatiquement ; pour les autres cas, choisissez ici.\n\nLe rapport de la maison indique les capteurs disparus jusqu'à ce que vous remplaciez le capteur, le retiriez de la surveillance ou laissiez la surveillance attendre un capteur (sa vérification est alors en pause dans WatchFor, son historique conservé). Avec « Notification Home Assistant uniquement », la surveillance attend un capteur tout de suite, et Réparations vous demande quoi faire.\n\n{home_note}"
)
S["options"]["step"]["init"]["menu_options"]["access"] = "Accès"
S["options"]["step"]["init"]["menu_option_descriptions"]["access"] = (
    "Ce que Home Assistant peut modifier dans WatchFor : lecture + écriture, cette maison seulement ou lecture seule."
)
S["options"]["step"]["access"] = {
    "title": "Accès",
    "description": "Actuellement : **{current}**. Pour le changer, reconnectez-vous à WatchFor et choisissez l'accès là-bas. Validez pour commencer.",
}
S["options"]["abort"]["reauth_started"] = (
    "Home Assistant vous demande de vous reconnecter à WatchFor : ouvrez la notification dans Paramètres."
)
S["options"]["error"].pop("plan_limit")
S["options"]["error"].pop("forbidden")
S["options"]["error"].pop("cannot_connect")
S["selector"]["watch_action"]["options"] = {
    "edit": "Modifier",
    "fix_sensors": "Corriger les capteurs manquants",
    "remove": "Retirer",
}
S["selector"]["remove_mode"]["options"] = {
    "delete": "Supprimer la maison et les vérifications créées",
    "pause": "Mettre la maison en pause (historique conservé)",
    "keep": "Les laisser actifs",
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
    "Tous les capteurs de la surveillance « {watch} » ont quitté Home Assistant : elle attend donc un capteur. Rien n'est vérifié, sa vérification est en pause dans WatchFor et son historique conservé."
)
_waiting["menu_options"] = {
    "pick": "Choisir un capteur…",
    "keep_waiting": "Continuer d'attendre (plus de rappels)",
    "remove": "Retirer la surveillance",
}
_waiting["menu_option_descriptions"]["pick"] = (
    "La surveillance le vérifie désormais ; sa vérification dans WatchFor continue."
)
S["issues"]["new_sensor"]["fix_flow"]["step"]["init"]["description"] = (
    "`{entity_id}` semble être le même appareil que celui qu'attend la surveillance. L'utiliser ? La surveillance commence à le vérifier et sa vérification dans WatchFor continue."
)
S["issues"]["sensor_back"]["fix_flow"]["step"]["init"]["description"] = (
    "`{entity_id}` est précisément le capteur qu'attend la surveillance, de retour dans Home Assistant. Le vérifier à nouveau ? La surveillance recommence à le vérifier et sa vérification dans WatchFor continue."
)
S["issues"]["home_waiting_for_slot"] = {
    "title": "Votre maison WatchFor attend une place libre",
    "description": "L'offre WatchFor de {organization} n'a pas de place de maison libre : WatchFor ne surveille donc pas encore cette maison. Libérez une place ou changez d'offre ; la maison démarre toute seule.",
}
S["issues"]["home_unmerged"] = {
    "title": "Cette maison a été retirée de WatchFor",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Ajouter à nouveau cette maison à WatchFor ?",
                "description": "La maison de {organization} a été retirée de WatchFor : rien ne la surveille donc de l'extérieur. Validez pour l'ajouter à nouveau, ou ignorez ceci pour la laisser de côté.",
            }
        },
        "abort": {"failed": "Impossible : {error}"},
    },
}
S["issues"]["home_too_many_checks"] = {
    "title": "Surveillances non envoyées à WatchFor : {count}",
    "description": "Une maison WatchFor a au plus {limit} vérifications. Ces surveillances dépassent la limite et ne sont pas envoyées à WatchFor, donc rien ne les surveille de l'extérieur : {watches}.\n\nRetirez ou regroupez des surveillances via Configurer pour les envoyer.",
}
S["issues"]["homes_unavailable"] = {
    "title": "WatchFor Homes n'est pas encore disponible pour votre organisation",
    "description": "WatchFor Homes n'est pas encore disponible pour {organization}, donc WatchFor ne surveille pas cette maison de l'extérieur. Vos surveillances sont toujours vérifiées dans Home Assistant, et vos moniteurs continuent de fonctionner.\n\nRestez sur WatchFor pour Home Assistant 0.6.x d'ici là. Home Assistant interroge à nouveau WatchFor une fois par jour ; cette note disparaît quand la maison est configurée.",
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
    "title": "WatchFor Homes n’est pas encore disponible pour votre organisation",
    "description": "WatchFor Homes n’est pas encore disponible pour {organization}, donc WatchFor ne vous alertera pas pour ces surveillances. Restez sur 0.6.x d’ici là – 0.7.0 arrête les anciens moniteurs par surveillance, et ils déclencheraient des alertes.\n\nVos surveillances sont toujours vérifiées dans Home Assistant et vos moniteurs continuent de fonctionner. Home Assistant redemande à WatchFor une fois par jour ; cette note disparaît dès que la maison est configurée.",
}
S["config"]["create_entry"]["created_no_home"] = (
    "WatchFor Homes n’est pas encore disponible pour votre organisation, donc WatchFor ne vous alertera pas pour ces surveillances. Restez sur 0.6.x d’ici là – 0.7.0 arrête les anciens moniteurs par surveillance, et ils déclencheraient des alertes. Une note dans Paramètres › Réparations vous dira quand cela change.\n\nÉgalement créé :\n{created}\n\n[Ouvrir WatchFor]({dashboard_url}). [Ce qui quitte votre maison]({privacy_url}).\n\nSi Home Assistant vous demande maintenant de nommer des appareils et de choisir des pièces, appuyez simplement sur **Ignorer et terminer**."
)
S["issues"]["home_blocked"] = {
    "title": "Cette connexion WatchFor ne peut pas ajouter cette maison",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Se reconnecter à WatchFor ?",
                "description": "WatchFor a refusé d’ajouter la maison de {organization} : {reason}\n\nCela arrive avec la connexion d’un membre qui n’est ni propriétaire ni administrateur, une clé en lecture seule, ou une clé « cette maison seulement » créée pour un autre Home Assistant. Validez pour vous reconnecter (ou coller une nouvelle clé) en tant que propriétaire ou administrateur. Home Assistant redemande aussi une fois par jour.",
            }
        },
        "abort": {"failed": "Impossible : {error}"},
    },
}
S["config"]["error"]["home_refused"] = (
    "WatchFor a refusé d’ajouter cette maison : cette connexion ou cette clé ne peut pas ajouter de maison (un membre qui n’est ni propriétaire ni administrateur, une clé en lecture seule, ou une clé « cette maison seulement » créée pour un autre Home Assistant). Connectez-vous en tant que propriétaire ou administrateur, ou utilisez une nouvelle clé."
)

# 0.7.0 QA: Homes availability told before the questions (a new install never
# hears about 0.6.x), a refusal at setup with WatchFor's reason and two ways
# on, a reconnect from Repairs that says why (never "expired").
S["config"]["step"]["homes_unavailable"] = {
    "title": "WatchFor Homes n’est pas encore disponible",
    "description": "WatchFor Homes n’est pas encore disponible pour {organization} – vos surveillances fonctionnent toujours dans Home Assistant, mais WatchFor ne peut pas vous alerter à leur sujet.\n\nVous pouvez terminer la configuration maintenant : Home Assistant interroge WatchFor une fois par jour et ajoute cette maison dès que Homes est disponible.",
}
S["config"]["step"]["home_refused"] = {
    "title": "WatchFor ne peut pas ajouter cette maison",
    "description": "WatchFor a refusé d’ajouter cette maison : {reason}\n\nCela arrive avec la connexion d’un membre qui n’est ni propriétaire ni administrateur, une clé en lecture seule, ou une clé « cette maison uniquement » créée pour un autre Home Assistant.",
    "menu_options": {
        "refused_finish": "Terminer sans maison (Paramètres › Réparations propose de se reconnecter)",
        "refused_back": "Revenir et se connecter en tant que propriétaire ou administrateur",
    },
}
S["config"]["step"]["reauth_home"] = {
    "title": "Reconnectez-vous pour que WatchFor ajoute cette maison",
    "description": "WatchFor a refusé d’ajouter la maison de {organization} : {reason}\n\nReconnectez-vous en tant que propriétaire ou administrateur de l’organisation, ou collez une clé en lecture + écriture. Vos surveillances continuent de fonctionner dans Home Assistant entre-temps.",
}
_tail = S["config"]["create_entry"]["created_no_home"].split("\n\n", 1)[1]
S["config"]["create_entry"]["created_no_home"] = (
    "WatchFor Homes n’est pas encore disponible pour votre organisation – vos surveillances fonctionnent toujours dans Home Assistant, mais WatchFor ne peut pas vous alerter à leur sujet. Home Assistant interroge WatchFor une fois par jour et ajoute cette maison dès que Homes est disponible ; une note dans Paramètres › Réparations le rappelle d’ici là."
    + "\n\n"
    + _tail
)
S["config"]["create_entry"]["created_home_blocked"] = (
    "Cette maison n’est pas dans WatchFor : WatchFor a refusé de l’ajouter ({reason}). Vos surveillances fonctionnent toujours dans Home Assistant, mais WatchFor ne peut pas vous alerter à leur sujet. Paramètres › Réparations propose de vous reconnecter en tant que propriétaire ou administrateur ; Home Assistant redemande aussi une fois par jour."
    + "\n\n"
    + _tail
)
S["config"]["error"].pop("home_refused")
S["issues"]["homes_unavailable_new"] = {
    "title": "WatchFor Homes n’est pas encore disponible pour votre organisation",
    "description": "WatchFor Homes n’est pas encore disponible pour {organization} – vos surveillances fonctionnent toujours dans Home Assistant, mais WatchFor ne peut pas vous alerter à leur sujet.\n\nHome Assistant redemande à WatchFor une fois par jour ; cette note disparaît dès que la maison est configurée.",
}
S["issues"]["home_blocked"]["fix_flow"]["abort"]["reconnect_started"] = (
    "Reconnectez-vous pour que WatchFor ajoute cette maison : ouvrez [WatchFor dans Paramètres › Appareils et services]({url}) et terminez la reconnexion là-bas. Cette note disparaît dès que la maison est ajoutée."
)

# QA batch 2: Repairs' own Ignore (in the note's menu) is named, never a
# button this dialog doesn't have.
S["issues"]["home_unmerged"]["fix_flow"]["step"]["init"]["description"] = (
    "La maison de {organization} a été retirée de WatchFor, donc plus rien ne la surveille de l’extérieur. Validez pour l’ajouter à nouveau. Pour la laisser de côté, fermez ceci et choisissez **Ignorer** dans le menu ⋮ de cette note, dans Paramètres › Réparations."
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
    + "Collez une clé API en lecture + écriture d’un propriétaire ou administrateur de l’organisation. Home Assistant redemande alors aussitôt à WatchFor.",
    "data": {"api_key": S["config"]["step"]["api_key"]["data"]["api_key"]},
}
_flow["error"] = {
    "invalid_auth": S["config"]["error"]["invalid_auth"],
    "cannot_connect": S["config"]["error"]["cannot_connect"],
    "wrong_organization": S["config"]["abort"]["wrong_organization"],
    "read_only": "Cette clé ne peut que lire. Créez une clé en lecture + écriture en tant que propriétaire ou administrateur.",
}
_flow["abort"].pop("reconnect_started")
_flow["abort"]["reconnect_reconfigure"] = (
    "Reconnectez-vous pour que WatchFor ajoute cette maison : ouvrez [WatchFor dans Paramètres › Appareils et services]({url}), choisissez ⋮ › **Reconfigurer** et connectez-vous en tant que propriétaire ou administrateur de l’organisation."
)
S["config"]["step"].pop("reauth_home")

# 0.7.1: one set of checks for a watch (Configure and the dashboard's editor).
S["options"]["error"]["value_number"] = "Saisissez un nombre, par exemple 20 ou 4,5."
S["options"]["error"]["value_required"] = "Remplissez ce champ."
S["options"]["error"]["too_long"] = "C'est trop long. Raccourcissez-le."

# 0.7.3: WatchFor no longer adds a dashboard itself (HACS review). Setup says
# how to add it, in Home Assistant's own words for the buttons.
_DASHBOARD_TIP = "**Votre tableau de bord WatchFor :** ouvrez [Paramètres › Tableaux de bord](/config/lovelace/dashboards), cliquez sur **Ajouter un tableau de bord**, choisissez **WatchFor** puis **Créer**. Il se construit tout seul à partir de cette maison."
for _step in (S["config"]["step"]["package"], S["options"]["step"]["monitors"]):
    _step["data"].pop("sidebar_dashboard")
    _step["data_description"].pop("sidebar_dashboard")
S["options"]["step"]["init"]["menu_option_descriptions"]["monitors"] = (
    "Les moniteurs WatchFor qui deviennent des appareils ici."
)
_visible = S["options"]["step"]["monitors"]["data_description"]
assert "le tableau de bord de la barre latérale" in _visible["monitors_visible_to"]
_visible["monitors_visible_to"] = _visible["monitors_visible_to"].replace(
    "le tableau de bord de la barre latérale", "le tableau de bord WatchFor"
)
for _key, _text in S["config"]["create_entry"].items():
    _head, _sep, _rest = _text.partition("\n\n")
    S["config"]["create_entry"][_key] = _head + "\n\n" + _DASHBOARD_TIP + _sep + _rest

if __name__ == "__main__":
    write_language("fr", S)
