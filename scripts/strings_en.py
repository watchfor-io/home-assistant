"""Source of truth for English strings (writes strings.json + translations/en.json)."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "watchfor"

entry_fields = {
    "config_entry_id": {
        "name": "WatchFor organization",
        "description": "Only needed when Home Assistant is connected to more than one WatchFor organization.",
    },
}
device_field = {
    "name": "Monitor",
    "description": "The WatchFor monitor (device) to act on.",
}
monitor_id_field = {
    "name": "Monitor ID",
    "description": "WatchFor monitor ID, if you don't pick a device.",
}
incident_field = {
    "name": "Incident ID",
    "description": "The incident number. Automations get it from the `watchfor_incident` event (`trigger.event.data.incident_id`).",
}

S = {
    "config": {
        "flow_title": "WatchFor: {name}",
        "step": {
            "user": {
                "title": "Connect WatchFor",
                "description": "WatchFor watches your home from the outside: if Home Assistant, the power or the internet goes down, you still get an alert. It also brings your WatchFor monitors into Home Assistant.\n\nNo account yet? Signing in lets you create one for free.",
                "menu_options": {
                    "oauth": "Sign in with WatchFor (or create a free account)",
                    "api_key": "Use an API key",
                },
                "menu_option_descriptions": {
                    "oauth": "Recommended. Opens watchfor.io; you sign in or sign up and approve access, then you come straight back here.",
                    "api_key": "Paste a key from WatchFor → Settings → API keys.",
                },
            },
            "auth": {
                "title": "Sign in to WatchFor",
                "description": "A WatchFor window opens. Sign in — or create a free account — and approve access for Home Assistant. You come straight back here afterwards.",
            },
            "api_key": {
                "title": "Paste your API key",
                "description": "Create a key in WatchFor: [Settings → API keys]({keys_url}). Choose the scope **Read + write** so Home Assistant can create its heartbeat monitors and acknowledge incidents.\n\nNo WatchFor account? [Create a free one]({signup_url}).",
                "data": {"api_key": "API key"},
                "data_description": {
                    "api_key": "Starts with wf_live_. It is stored only in Home Assistant and never shown again."
                },
                "sections": {
                    "advanced": {
                        "name": "Advanced",
                        "data": {"server": "WatchFor server"},
                        "data_description": {
                            "server": "Keep the default (watchfor.io) unless you use another WatchFor server."
                        },
                    }
                },
            },
            "read_only": {
                "title": "This key can only read",
                "description": "With a read-only key you will see your WatchFor monitors in Home Assistant, but WatchFor cannot watch this home (that needs a key with the **Read + write** scope) and actions like acknowledging incidents won't work.\n\nYou can [create a write key]({keys_url}) and change it later under the integration's ⋮ → Reconfigure. Continue with read-only?",
            },
            "organization": {
                "title": "Which organization?",
                "description": "Your WatchFor account belongs to several organizations. Pick the one this home should use.",
                "data": {"organization": "Organization"},
            },
            "package": {
                "title": "What should WatchFor watch?",
                "description": "Everything is already ticked — just press **Submit** and monitoring starts. You can change it any time under Configure.\n\n**Your home from the internet:** {outside}\n**Found in this home:** {found}; {batteries}.\n**Plan:** {plan} — {used} of {limit} monitors in use, {free_slots} free. Each watch below uses one monitor.\n\nOnly what you pick leaves your home, and only as a short reason when something is wrong ([what leaves your home]({privacy_url})).",
                "data": {
                    "alive": "This Home Assistant is online",
                    "backups": "Backups",
                    "device_health": "Device health",
                    "system_health": "System health",
                    "zigbee": "Zigbee coordinator",
                    "suggestions": "Watch these from outside too",
                    "check_reachable": "Check if my Home Assistant is reachable from the internet",
                    "show_monitors": "Show my WatchFor monitors and hosts in Home Assistant",
                    "sidebar_dashboard": "Show WatchFor in the sidebar",
                    "monitor_scope": "Which monitors",
                },
                "data_description": {
                    "alive": "Alerts you from outside within minutes if Home Assistant, the power or the internet goes down. Planned restarts never alert.",
                    "backups": "Alerts when an automatic backup fails or none succeeded for 3 days. Ticked only when automatic backups are set up (Settings › System › Backups) — otherwise it would alert right away.",
                    "device_health": "Alerts when devices drop off (unavailable for 15 min) or a battery falls below 20 %.",
                    "system_health": "Alerts when updates wait for 2 weeks, repairs are open or an integration fails to load.",
                    "zigbee": "One alert when the Zigbee2MQTT bridge or ZHA stops for 2 minutes — instead of one for every Zigbee device.",
                    "suggestions": "Ready-made watches for sensors we found. Each one is a WatchFor monitor.",
                    "check_reachable": "Sends your internet address once to WatchFor's probes to test it. Leave it off if you prefer not to.",
                    "show_monitors": "Each monitor becomes a device with a problem sensor, an incident event, a pause switch and a check-now button.",
                    "sidebar_dashboard": "Adds a WatchFor dashboard to the sidebar. It builds itself; you can edit or hide it like any dashboard.",
                    "monitor_scope": "Your organization has {monitors} monitors. To keep Home Assistant fast, show only the monitors tagged home-assistant (problems from all monitors still appear in the WatchFor card and sensors).",
                },
                "sections": {
                    "advanced": {
                        "name": "Advanced",
                        "data": {
                            "device_integrations": "Device health watches devices of",
                            "ignore_orphaned": "Ignore devices of integrations that aren't running",
                            "extra_tags": "Extra tags",
                        },
                        "data_description": {
                            "device_integrations": "Untick integrations you don't care about, e.g. one you are removing.",
                            "ignore_orphaned": "Devices of an integration that is disabled, not loaded or removed stay “unavailable” for good: leftovers, not devices that dropped off.",
                            "extra_tags": "Added to every monitor created here, e.g. to group several homes.",
                        },
                    }
                },
            },
            "outside": {
                "title": "Your home from the internet",
                "description": "{result}",
                "data": {
                    "outside_checks": "Check my remote-access address from outside"
                },
                "data_description": {
                    "outside_checks": "An HTTPS check every 5 minutes and a certificate-expiry check from {region}, the probe region closest to you. Uses 2 monitors."
                },
            },
            "reauth_confirm": {
                "title": "Sign in to WatchFor again",
                "description": "The WatchFor sign-in for {organization} has expired. Sign in again to keep the monitors in Home Assistant up to date. (Home Assistant kept sending its heartbeats to WatchFor meanwhile.)",
            },
        },
        "progress": {
            "analyze": "Looking at your plan, your devices and whether Home Assistant can be reached from the internet… (a few seconds)",
        },
        "error": {
            "invalid_server": "Use an https:// address (plain http only for a server on this computer).",
            "invalid_auth": "That key doesn't work. Check that you copied the whole key and that it wasn't revoked.",
            "cannot_connect": "Can't reach WatchFor. Check the internet connection of Home Assistant and try again.",
            "plan_limit": "That needs {needed} monitors but your plan has {free_slots} free. Untick a few items or upgrade the plan.",
            "unknown": "Something unexpected went wrong. Try again.",
        },
        "abort": {
            "already_configured": "This WatchFor organization is already connected.",
            "reauth_successful": "Signed in again. Everything is back to normal.",
            "reconfigure_successful": "Saved.",
            "wrong_organization": "That key or account belongs to a different WatchFor organization. Use one for the organization you connected originally.",
            "oauth_unavailable": "Sign-in with WatchFor isn't available right now. Use an API key instead.",
            "no_organization": "Your WatchFor account has no organization yet. Finish the sign-up on watchfor.io, then add the integration again.",
            "cannot_connect": "Can't reach WatchFor. Try again in a minute.",
            "user_rejected_authorize": "You didn't approve access in WatchFor. Try again or use an API key.",
            "oauth_error": "The WatchFor sign-in didn't work. Try again or use an API key.",
            "oauth_failed": "The WatchFor sign-in didn't work. Try again or use an API key.",
            "oauth_unauthorized": "WatchFor didn't accept the sign-in. Try again or use an API key.",
            "oauth_timeout": "WatchFor took too long to answer. Try again or use an API key.",
            "authorize_url_timeout": "WatchFor took too long to answer. Try again or use an API key.",
            "no_url_available": "Home Assistant doesn't know its own address, so the sign-in can't come back here. Use an API key instead.",
            "missing_configuration": "Sign-in with WatchFor isn't set up. Use an API key instead.",
            "missing_credentials": "Sign-in with WatchFor isn't set up. Use an API key instead.",
            "oauth_implementation_unavailable": "Sign-in with WatchFor isn't available right now. Use an API key instead.",
        },
        "create_entry": {
            "created": "WatchFor is now watching your home. Created in WatchFor:\n{created}\n\nAlerts go wherever your WatchFor notifications go (email by default). In the [WatchFor dashboard]({dashboard_url}) you can add Slack, Telegram, Discord, ntfy or another of the 16 channel types. [What leaves your home]({privacy_url}).\n\nIf Home Assistant now asks you to name devices and pick areas, you can just press **Skip and finish**.",
            "created_partial": "WatchFor is now watching your home. Created in WatchFor:\n{created}\n\nNot created:\n{failed}\n\nAlerts go wherever your WatchFor notifications go (email by default). In the [WatchFor dashboard]({dashboard_url}) you can add Slack, Telegram, Discord, ntfy or another of the 16 channel types. [What leaves your home]({privacy_url}).\n\nIf Home Assistant now asks you to name devices and pick areas, you can just press **Skip and finish**.",
            "default": "WatchFor is connected.",
        },
    },
    "options": {
        "step": {
            "init": {
                "title": "WatchFor",
                "menu_options": {
                    "add_watch": "Add a watch",
                    "manage_watches": "Edit or remove watches",
                    "sensor_groups": "Sensor groups: judged by WatchFor",
                    "presets": "Built-in watches (online, backups, devices, system, Zigbee)",
                    "devices": "Device health and Zigbee",
                    "monitors": "Monitors shown in Home Assistant",
                    "ai": "Connect AI assistants",
                    "advanced": "Advanced settings",
                },
                "menu_option_descriptions": {
                    "add_watch": "Alert from outside when something in your home is wrong — a leak, a door left open, a freezer too warm.",
                    "manage_watches": "Change a watch's rule or remove it.",
                    "sensor_groups": "Watches WatchFor judges from your sensors' values, and the sensors Home Assistant sends.",
                    "presets": "Turn the ready-made watches on or off.",
                    "devices": "Which integrations device health watches, leftovers to ignore, Zigbee coordinators.",
                    "monitors": "Which WatchFor monitors become devices here, and the sidebar dashboard.",
                    "ai": "Ask an AI assistant “What's down?” or let it acknowledge incidents.",
                    "advanced": "Timings, thresholds, ignored devices and what happens on removal.",
                },
            },
            "add_watch": {
                "title": "Add a watch",
                "description": "Pick anything in your home — entities, devices, areas, floors or labels — and tell WatchFor when to alert. WatchFor alerts from outside, so it still works when your phone can't reach home. People, phones and location sensors are only included when you pick them one by one.",
                "data": {
                    "name": "Name",
                    "target": "What to watch",
                    "integration": "Only entities of this integration",
                    "condition": "Alert when",
                },
                "data_description": {
                    "name": "Shown in alerts, e.g. “Freezer too warm”.",
                    "target": "Areas, floors, labels and devices include their entities — also ones you add later.",
                    "integration": "Optional, e.g. mqtt for Zigbee2MQTT devices.",
                    "condition": "What counts as a problem.",
                },
            },
            "watch_details": {
                "title": "Condition settings",
                # QA 0.7.1: how urgent is set in WatchFor per group (describe.py).
                "description": "{urgency}",
                "data": {
                    "below_value": "Below",
                    "above_value": "Above",
                    "state": "State",
                    "value": "Value",
                    "attribute": "Attribute",
                    "for_minutes": "Lasts at least",
                    "stale_hours": "Silent for more than",
                    "stale_basis": "Count as a sign of life",
                },
                "data_description": {
                    "below_value": "A number in the entity's own unit, e.g. 20 for 20 %.",
                    "above_value": "A number in the entity's own unit, e.g. -12 for a freezer.",
                    "state": "Pick the state as the entity shows it — for a door that is Open or Closed.",
                    "value": "The attribute value to alert on.",
                    "attribute": "As shown under Attributes in the entity's details.",
                    "for_minutes": "Ignore short blips: alert only when it lasts this long.",
                    "stale_basis": "What counts as the entity still being alive.",
                },
            },
            "watch_schedule": {
                "title": "Must happen by",
                # QA 0.7.1: how urgent is set in WatchFor per group (describe.py).
                "description": "{urgency}",
                "data": {
                    "deadline": "Deadline (every day)",
                    "trigger": "What has to happen",
                    "for_minutes": "Grace after the deadline",
                },
                "data_description": {
                    "deadline": "In Home Assistant's time zone.",
                    "trigger": "One of the picked automations runs, what you picked changes state, or a custom event fires.",
                    "for_minutes": "WatchFor alerts this many minutes after the deadline if it still hasn't happened.",
                },
            },
            "watch_event": {
                "title": "Which event?",
                "data": {"event_type": "Event type"},
                "data_description": {
                    "event_type": "The event_type your automation or script fires, e.g. backup_finished."
                },
            },
            "watch_state_to": {
                "title": "Which state?",
                "data": {"state": "State it has to reach"},
                "data_description": {"state": "Leave empty if any change counts."},
            },
            "watch_confirm": {
                "title": "Looks right?",
                "description": "**{preview}**\n\nThis watch covers {count} right now. Saving creates one WatchFor monitor.",
            },
            "watch_confirm_private": {
                "title": "Looks right?",
                "description": "**{preview}**\n\nThis watch covers {count} right now. Saving creates one WatchFor monitor.\n\n🔒 This watch includes a person, a phone or a location sensor. WatchFor only learns that the rule matched — never where anyone is.",
            },
            "sensor_groups": {
                "title": "Sensor groups: judged by WatchFor",
                "description": "WatchFor judges these watches with the sensor groups set up in WatchFor (water leak, smoke, batteries, offline devices …). Home Assistant sends the values of the sensors listed — every few minutes, and leak, smoke, gas and CO changes right away — and no longer judges these watches itself. Each name opens that watch's rules in WatchFor.\n\n{watches}\n\nSent for each sensor: name, entity ID (unless turned off in Advanced settings), area, type, value or state, unit and when it changed. Motion, occupancy, presence and other sensors without a value worth sending: only whether they are online. Never sent: attributes, people, phones, places. [What leaves your home]({privacy_url})",
            },
            "manage_watches": {
                "title": "Edit or remove a watch",
                "data": {"watch": "Watch", "action": "What to do"},
            },
            "presets": {
                "title": "Built-in watches",
                "data": {
                    "alive": "This Home Assistant is online",
                    "backups": "Backups",
                    "device_health": "Device health",
                    "system_health": "System health",
                    "zigbee": "Zigbee coordinator",
                    "remove_mode": "When you turn one off",
                },
                "data_description": {
                    "alive": "Alerts you from outside within minutes if Home Assistant, the power or the internet goes down. Planned restarts never alert.",
                    "backups": "Alerts when an automatic backup fails or none succeeded for 3 days. Needs automatic backups (Settings › System › Backups).",
                    "device_health": "Alerts when devices drop off or a battery runs low (limits under Advanced settings).",
                    "system_health": "Alerts when updates wait for 2 weeks, repairs are open or an integration fails to load.",
                    "zigbee": "One alert when the Zigbee2MQTT bridge or ZHA stops for 2 minutes; device health then doesn't list every Zigbee device.",
                    "remove_mode": "What happens to the WatchFor monitor of a watch you turn off.",
                },
            },
            "devices": {
                "title": "Device health and Zigbee",
                "description": "Device health reports two things: **devices that go offline** (stay unavailable) and **low batteries**. Pick the integrations for each — the numbers show how many devices each one has here. Phones (Mobile App) are left out of the battery check on new installs: a phone running low is normal. Integrations that are disabled or removed are ignored automatically.",
                "data": {
                    "scope_quick": "Quick choice",
                    "battery_integrations": "Low batteries: check batteries of",
                    "device_integrations": "Offline devices: watch devices of",
                    "ignore_orphaned": "Ignore devices of integrations that aren't running",
                    "ignore_media_devices": "Don't count TVs, speakers and consoles as offline",
                    "coordinators": "Zigbee coordinators to watch",
                },
                "data_description": {
                    "scope_quick": "“Keep the lists below” uses your ticks; the other choices replace both lists when you submit.",
                    "battery_integrations": "Only integrations also ticked above count. Integrations you add later are checked too.",
                    "device_integrations": "Integrations you add later are watched too.",
                    "ignore_orphaned": "Devices of an integration that is disabled, not loaded or removed stay “unavailable” for good: leftovers, not devices that dropped off.",
                    "ignore_media_devices": "They are often switched off. They still show in Device health's details, as “not counted”.",
                    "coordinators": "Used by the Zigbee coordinator watch (Built-in watches). A ZHA that never started since Home Assistant started is not counted — System health reports it.",
                },
            },
            "monitors": {
                "title": "Monitors shown in Home Assistant",
                "description": "Showing fewer monitors keeps Home Assistant fast. Problems of every monitor still reach the WatchFor card and the organization sensors.",
                "data": {
                    "monitor_scope": "Show",
                    "monitor_tags": "Tags",
                    "show_hosts": "Show servers (hosts)",
                    "sidebar_dashboard": "Show WatchFor in the sidebar",
                    "monitors_visible_to": "Who sees monitors and incidents",
                },
                "data_description": {
                    "monitor_tags": "Used when showing tagged monitors only.",
                    "sidebar_dashboard": "The WatchFor dashboard this integration added. Turning it off removes that dashboard; dashboards you made yourself are never touched.",
                    "monitors_visible_to": "Administrators only: other Home Assistant users, and voice, see only your home's health (the watches and their states) in the WatchFor card, the sidebar dashboard and Assist, and the logbook and incident events name no monitor. Home Assistant can't hide entities from some users, so WatchFor's devices stay visible to everyone: each monitor and server shown here, and the organization with its name, counts, incident events and maintenance calendar. “None” above removes the monitors and servers.",
                },
            },
            "ai": {
                "title": "Connect AI assistants",
                "description": "**Already working:** your AI assistant ({agents}) can read WatchFor — ask it “What's down?” or “Is my website up?”. To let it acknowledge incidents, start maintenance or set up watches, turn on **Assist may make changes** under Advanced settings. Even then only Home Assistant administrators can, and the assistant asks first.",
                "sections": {
                    "advanced": {
                        "name": "Advanced: all WatchFor tools",
                        "data": {
                            "prepare_mcp": "Prepare WatchFor sign-in for the MCP client"
                        },
                        "data_description": {
                            "prepare_mcp": "Connects WatchFor's own MCP server ({mcp_url}) through Home Assistant's Model Context Protocol integration. **Careful:** Home Assistant's AI then gets WatchFor's full tool set with your account's access, including deleting monitors, alert rules and status pages. Home Assistant doesn't stop or confirm these tools, and anyone who can talk to that assistant, also by voice, can use them. Home Assistant prepares the sign-in; you then add that integration and paste the address."
                        },
                    }
                },
            },
            "ai_no_agent": {
                "title": "Connect AI assistants",
                "description": "No AI conversation agent yet. Add one (OpenAI, Google Gemini, Anthropic, Ollama…) under Settings › Devices & services, allow it to control Home Assistant, then ask it “What's down?”. Home Assistant's built-in Assist without AI doesn't understand these questions.",
                "sections": {
                    "advanced": {
                        "name": "Advanced: all WatchFor tools",
                        "data": {
                            "prepare_mcp": "Prepare WatchFor sign-in for the MCP client"
                        },
                        "data_description": {
                            "prepare_mcp": "Connects WatchFor's own MCP server ({mcp_url}) through Home Assistant's Model Context Protocol integration. **Careful:** Home Assistant's AI then gets WatchFor's full tool set with your account's access, including deleting monitors, alert rules and status pages. Home Assistant doesn't stop or confirm these tools, and anyone who can talk to that assistant, also by voice, can use them. Home Assistant prepares the sign-in; you then add that integration and paste the address."
                        },
                    }
                },
            },
            "advanced": {
                "title": "Advanced settings",
                "data": {
                    "assist_actions": "Assist may make changes",
                    "voice_acknowledge": "Voice may acknowledge incidents",
                    "report_ok_items": "Include healthy sensors in reports",
                    "send_entity_ids": "Send entity IDs with sensor values",
                    "poll_interval": "Check WatchFor every",
                    "silence_minutes": "Alert when Home Assistant is silent for",
                    "restart_grace_minutes": "A planned restart may take up to",
                    "unavailable_minutes": "A device counts as gone after",
                    "include_unknown": "Also count “unknown” as gone",
                    "battery_threshold": "Low battery limit",
                    "exclude_entities": "Ignore these entities",
                    "exclude_devices": "Ignore these devices",
                    "update_days": "Updates may wait",
                    "backup_max_age_hours": "Alert when the last backup is older than",
                    "extra_tags": "Extra tags on monitors created here",
                    "remove_mode": "When this integration is removed",
                },
                "data_description": {
                    "assist_actions": "Lets an AI assistant acknowledge incidents, start maintenance and set up watches when a Home Assistant administrator asks it to. It asks before acting, but text from WatchFor could mislead it, so turn this on only if you need it. Off: it can only read WatchFor.",
                    "voice_acknowledge": "Voice assistants don't know who is speaking, so by default they can only read WatchFor. Turn this on to let them acknowledge incidents too — nothing else.",
                    "report_ok_items": "Each report to WatchFor lists the watched sensors with a problem; with this on it also lists the ones that are fine (name, area, state), up to 10 KB. Off: problems and counts only.",
                    "send_entity_ids": "Only for watches WatchFor judges (sensor groups): their reports include each sensor's entity ID (e.g. binary_sensor.kitchen_leak), which helps support. Off: only a key that can't be traced back (names are still sent).",
                    "poll_interval": "How often Home Assistant asks WatchFor for news (every 60 s ≈ 1–2 requests a minute).",
                    "silence_minutes": "The “Home Assistant online” watch alerts when WatchFor hears nothing for this long. With these settings and your plan, WatchFor alerts after about {alive_detect} min without contact.",
                    "restart_grace_minutes": "The longest wait after a restart. A planned restart opens a maintenance window this long, so it doesn't alert; it ends as soon as Home Assistant is back. Checks judge as soon as every device that was online is back, at the latest after this time.",
                    "unavailable_minutes": "Device health counts a device as gone when it stays unavailable this long.",
                    "include_unknown": "Some integrations show “unknown” instead of “unavailable” when a device is gone.",
                    "battery_threshold": "Device health alerts when a battery is below this.",
                    "exclude_entities": "Never counted by Device health or System health.",
                    "exclude_devices": "Never counted by Device health — e.g. a device you unplugged on purpose.",
                    "update_days": "System health alerts when an update waits longer than this.",
                    "backup_max_age_hours": "The Backups watch alerts when the last successful automatic backup is older.",
                    "extra_tags": "Added to every WatchFor monitor this Home Assistant creates, e.g. to group several homes.",
                    "remove_mode": "What happens to the WatchFor monitors this Home Assistant created.",
                },
            },
        },
        "error": {
            "attribute_private": "Location attributes (latitude, address, …) can't be watched — they would leave your home.",
            "target_required": "Pick at least one entity, device, area, floor, label or integration.",
            "plan_limit": "Your WatchFor plan has no free monitor left. Remove a watch or upgrade the plan.",
            "forbidden": "WatchFor refused: this key or account can't create monitors (needs write access).",
            "cannot_connect": "Can't reach WatchFor. Try again.",
        },
        "abort": {
            "ai_done": "Nothing changed. WatchFor's tools stay available to your AI assistant.",
            "mcp_ready": "Ready. Now add the Model Context Protocol integration (Settings › Devices & services › Add integration, or [this link]({start_url})), paste {mcp_url}, choose **WatchFor** when asked for credentials and approve access. Then enable it under your conversation agent's settings.",
            "mcp_failed": "Couldn't prepare the sign-in: {error}",
            "not_loaded": "WatchFor isn't running right now (check the connection), so watches can't be changed.",
        },
    },
    "selector": {
        "device_scope_quick": {
            "options": {
                "keep": "Keep the lists below",
                "only_mqtt": "Only MQTT (Zigbee2MQTT)",
                "none": "None (no offline devices, no batteries)",
                "all": "Every integration",
            }
        },
        "monitors_visible_to": {
            "options": {
                "everyone": "Everyone",
                "admins": "Administrators only",
            }
        },
        "monitor_scope": {
            "options": {
                "all": "All monitors",
                "tags": "Only monitors with these tags",
                "none": "None",
            }
        },
        "condition": {
            "options": {
                "below": "a number drops below…",
                "above": "a number goes above…",
                "state_is": "the state is…",
                "state_not": "the state is not…",
                "unavailable": "it is unavailable or unknown",
                "stale": "it stops reporting",
                "attribute_is": "an attribute equals…",
                "happens_by": "something hasn't happened by a time each day",
            }
        },
        "stale_basis": {
            "options": {
                "last_reported": "Any report (even the same value)",
                "last_updated": "Any update",
                "last_changed": "A changed value",
            }
        },
        "trigger": {
            "options": {
                "state": "What I picked changes state",
                "automation": "One of the picked automations runs",
                "event": "A custom event fires",
            }
        },
        "watch_action": {
            "options": {
                "edit": "Edit",
                "remove_delete": "Remove and delete its WatchFor monitor",
                "remove_pause": "Remove and pause its WatchFor monitor (keep history)",
                "remove_keep": "Remove, keep the WatchFor monitor",
            }
        },
        "remove_mode": {
            "options": {
                "delete": "Delete the monitors it created",
                "pause": "Pause them (keep history)",
                "keep": "Keep them running",
            }
        },
    },
    "entity": {
        "binary_sensor": {
            "monitor_problem": {
                "name": "Status",
                "state_attributes": {
                    "status": {
                        "name": "WatchFor status",
                        "state": {
                            "up": "Up",
                            "degraded": "Degraded",
                            "down": "Down",
                            "paused": "Paused",
                            "unknown": "Unknown",
                        },
                    },
                    "maintenance": {"name": "In maintenance"},
                    "last_check_failed": {"name": "Last check failed (not confirmed)"},
                    "reason": {"name": "Reason"},
                    "incident_id": {"name": "Incident"},
                    "incident_url": {"name": "Incident in WatchFor"},
                    "since": {"name": "Since"},
                    "severity": {
                        "name": "Severity",
                        "state": {"critical": "Critical", "warning": "Warning"},
                    },
                    "locations": {"name": "Failing locations"},
                    "last_incident_id": {"name": "Last incident"},
                    "last_incident_reason": {"name": "Last incident reason"},
                    "last_incident_since": {"name": "Last incident started"},
                    "last_incident_resolved_at": {"name": "Last incident resolved"},
                },
            },
            "host_online": {
                "name": "Online",
                "state_attributes": {
                    "status": {
                        "name": "WatchFor status",
                        "state": {
                            "online": "Online",
                            "stale": "Late",
                            "offline": "Offline",
                            "never": "Never reported",
                        },
                    }
                },
            },
            "organization_problem": {"name": "Overall status"},
            "watch": {"state_attributes": {"reason": {"name": "Reason"}}},
            "watch_alive": {
                "name": "Home Assistant online",
                "state_attributes": {"reason": {"name": "Reason"}},
            },
            "watch_backups": {
                "name": "Backups",
                "state_attributes": {"reason": {"name": "Reason"}},
            },
            "watch_device_health": {
                "name": "Device health",
                "state_attributes": {"reason": {"name": "Reason"}},
            },
            "watch_system_health": {
                "name": "System health",
                "state_attributes": {"reason": {"name": "Reason"}},
            },
            "watch_zigbee": {
                "name": "Zigbee coordinator",
                "state_attributes": {"reason": {"name": "Reason"}},
            },
        },
        "sensor": {
            "open_incidents": {
                "name": "Open incidents",
                "unit_of_measurement": "incidents",
            },
            "monitors_down": {
                "name": "Monitors down",
                "unit_of_measurement": "monitors",
            },
            "monitors_degraded": {
                "name": "Monitors degraded",
                "unit_of_measurement": "monitors",
            },
            "monitors_total": {"name": "Monitors"},
            "health_score": {"name": "Health score"},
            "monitor_status": {
                "name": "WatchFor status",
                "state": {
                    "up": "Up",
                    "degraded": "Degraded",
                    "down": "Down",
                    "paused": "Paused",
                    "unknown": "Unknown",
                },
            },
            "response_time": {"name": "Response time"},
            "uptime_30d": {"name": "Uptime (30 days)"},
            "last_check": {"name": "Last check"},
            "ssl_days_left": {"name": "Certificate expires in"},
            "ssl_expires": {"name": "Certificate expiry"},
            "domain_days_left": {"name": "Domain expires in"},
            "domain_expires": {"name": "Domain expiry"},
            "cpu": {"name": "CPU"},
            "memory": {"name": "Memory"},
            "disk": {"name": "Disk"},
            "last_seen": {"name": "Last seen"},
        },
        "switch": {"monitoring": {"name": "Monitoring"}},
        "button": {"check_now": {"name": "Check now"}},
        "event": {
            "incident": {
                "name": "Incident",
                "state_attributes": {
                    "event_type": {
                        "state": {
                            "incident_opened": "Opened",
                            "incident_acknowledged": "Acknowledged",
                            "incident_resolved": "Resolved",
                        }
                    }
                },
            },
            "organization_incident": {
                "name": "Incident",
                "state_attributes": {
                    "event_type": {
                        "state": {
                            "incident_opened": "Opened",
                            "incident_acknowledged": "Acknowledged",
                            "incident_resolved": "Resolved",
                        }
                    }
                },
            },
        },
        "image": {"screenshot": {"name": "Last screenshot"}},
        "calendar": {"maintenance": {"name": "Maintenance"}},
    },
    "device_automation": {
        "trigger_type": {
            "went_down": "Went down",
            "recovered": "Recovered (up again)",
            "certificate_expires": "Certificate expires within the given days",
            "domain_expires": "Domain expires within the given days",
            "incident_opened": "Incident opened",
            "incident_acknowledged": "Incident acknowledged",
            "incident_resolved": "Incident resolved",
            "went_offline": "Server went offline",
            "came_online": "Server came back online",
            "disk_above": "Disk use rose above the given percent",
            "watch_problem": "{entity_name} reports a problem",
            "watch_ok": "{entity_name} is OK again",
        },
        "condition_type": {
            "is_down": "Is down",
            "is_up": "Is up",
            "certificate_within": "Certificate expires within the given days",
            "domain_within": "Domain expires within the given days",
            "has_open_incident": "Has an open incident",
            "is_offline": "Server is offline",
            "is_online": "Server is online",
            "disk_above": "Disk use is above the given percent",
            "watch_is_problem": "{entity_name} reports a problem",
            "watch_is_ok": "{entity_name} is OK",
        },
        "action_type": {
            "check_now": "Check now",
            "pause": "Pause monitoring",
            "resume": "Resume monitoring",
            "acknowledge": "Acknowledge the open incident",
            "start_maintenance": "Start maintenance",
        },
        "extra_fields": {
            "days": "Days",
            "percent": "Percent",
            "duration": "Duration",
            "for": "For at least",
        },
        "extra_fields_descriptions": {
            "days": "When this many days or fewer are left (14 = two weeks or less).",
            "percent": "When the server's disk use is above this percent.",
            "duration": "How long the maintenance window lasts, in minutes. Alerts are held during it.",
            "for": "Fire only once the state has lasted this long.",
        },
    },
    "exceptions": {
        "automation_device_missing": {
            "message": "The WatchFor device {device_id} is gone or not loaded yet."
        },
        "automation_entity_missing": {
            "message": "The WatchFor device {device_id} has no enabled {key} entity; enable it under the device's entities."
        },
        "admin_required": {
            "message": "Only a Home Assistant administrator can change WatchFor monitors."
        },
        "auth_failed": {"message": "WatchFor rejected the key or the sign-in expired."},
        "organization_gone": {
            "message": "Your WatchFor account no longer has access to this organization."
        },
        "rate_limited": {
            "message": "WatchFor asked Home Assistant to slow down; trying again later."
        },
        "update_failed": {"message": "Could not read WatchFor: {error}"},
        "cannot_connect": {"message": "Can't reach WatchFor: {error}"},
        "action_failed": {"message": "WatchFor couldn't do that: {error}"},
        "forbidden": {
            "message": "Not allowed by WatchFor (key needs write access, or a plan limit): {error}"
        },
        "conflict": {"message": "Not possible right now: {error}"},
        "entry_not_found": {
            "message": "That WatchFor organization isn't set up in Home Assistant."
        },
        "entry_not_loaded": {"message": "WatchFor isn't connected right now."},
        "entry_ambiguous": {
            "message": "More than one WatchFor organization is connected; choose one."
        },
        "not_a_monitor": {"message": "Device {device_id} is not a WatchFor monitor."},
        "monitor_required": {
            "message": "Pick a monitor (device) or give a monitor ID."
        },
        "incident_required": {
            "message": "Give an incident ID or pick the monitor whose incident you mean."
        },
        "no_open_incident": {"message": "That monitor has no open incident."},
    },
    "issues": {
        "too_many_monitors": {
            "title": "Showing {limit} of {total} WatchFor monitors",
            "description": "{organization} has {total} monitors; Home Assistant shows the first {limit} to stay light. Choose fewer under WatchFor → Configure → Monitors shown in Home Assistant (for example only monitors tagged home-assistant).",
        },
        "plan_limit": {
            "title": "WatchFor plan is full",
            "description": "WatchFor couldn't create a monitor for {organization}: {error}\n\nRemove a watch under Configure or upgrade the WatchFor plan; Home Assistant retries on the next restart or reload.",
        },
        "watch_entities_missing": {
            "title": "“{watch}” watches entities that no longer exist",
            "description": "The watch “{watch}” names {count} entities that Home Assistant no longer has: {entities}. They were removed or renamed, so nothing checks them. The watch keeps judging the entities that are left; if none is left, it reports a problem to WatchFor.\n\nOpen *Settings › Devices & services › WatchFor › Configure › Edit or remove watches* and pick the entities again.",
        },
        "heartbeat_failed": {
            "title": "WatchFor monitor couldn't be created",
            "description": "Creating a monitor for {organization} failed: {error}\n\nReload the integration to retry.",
        },
        "heartbeat_missing": {
            "title": "WatchFor monitor for “{watch}” was deleted",
            "fix_flow": {
                "step": {
                    "confirm": {
                        "title": "Create it again?",
                        "description": "The WatchFor monitor behind “{watch}” no longer exists, so this watch can't alert. Create a new one?",
                    }
                },
                "abort": {
                    "failed": "Couldn't create it: {error}",
                    "reports_through_home": "Nothing to do: “{watch}” now reports through the home in WatchFor, so its old monitor isn't needed any more.",
                },
            },
        },
        "entry_down": {
            "title": "{name} hasn't started: {devices} can't report",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} hasn't started",
                        "description": "{name} hasn't started {since}, so {counted}. If you removed this device, delete its entry in **Settings › Devices & services** ([open {integration}]({entry_url})) and the alert closes. If it should be running, check that it has power and is online.\n\nOr stop watching it here: only its devices are left out (undo it under Configure › Advanced settings › Ignore these devices).",
                        "menu_options": {
                            "stop_watching": "Stop watching {name}",
                        },
                    }
                },
                "abort": {"failed": "Couldn't change it: {error}"},
            },
        },
        "matter_down": {
            "title": "{name} offline: {devices} can't report",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} offline",
                        "description": "{name} can't reach the Matter Server {since}, so {counted}. Check that the Matter Server app (Settings › Apps) or your own Matter server is running. Once it is, Home Assistant reconnects on its own within 10 minutes; reload {name} in **Settings › Devices & services** ([open it]({entry_url})) to reconnect at once.\n\nOr stop watching its devices here (undo it under Configure).",
                        "menu_options": {
                            "stop_watching": "Stop watching {name}'s devices",
                        },
                    }
                },
                "abort": {"failed": "Couldn't change it: {error}"},
            },
        },
        "zwave_down": {
            "title": "{name} offline: {devices} can't report",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} offline",
                        "description": "{name} can't reach Z-Wave JS {since}, so {counted}. Check that the Z-Wave JS app (Settings › Apps) or your own Z-Wave JS server is running and the Z-Wave stick is plugged in. Once it is, Home Assistant reconnects on its own within 10 minutes; reload {name} in **Settings › Devices & services** ([open it]({entry_url})) to reconnect at once.\n\nOr stop watching its devices here (undo it under Configure).",
                        "menu_options": {
                            "stop_watching": "Stop watching {name}'s devices",
                        },
                    }
                },
                "abort": {"failed": "Couldn't change it: {error}"},
            },
        },
        "integration_down": {
            "title": "{name} isn't running: {devices} can't report",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} isn't running",
                        "description": "{name} has failed to start {since}, so {counted}. {moved} (for example Zigbee2MQTT), disable or delete {name} in **Settings › Devices & services** ([open it]({entry_url})) and the alert closes. If {name} should be running, check its logs.\n\nOr stop watching its devices here (undo it under Configure).",
                        "menu_options": {
                            "stop_watching": "Stop watching {name}'s devices",
                        },
                    }
                },
                "abort": {"failed": "Couldn't change it: {error}"},
            },
        },
        "abandoned_integration": {
            "title": "If you no longer use {name}, stop watching it",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "If you no longer use {name}…",
                        "description": "{count} devices of {name} have been offline for more than 6 hours{since}. If you no longer use {name} — for example after moving from ZHA to Zigbee2MQTT — WatchFor can stop watching it. If this is an outage, keep watching.\n\nRemoving or disabling {name} in Home Assistant ([open it](/config/integrations/integration/{domain})) clears this as well. WatchFor never removes or disables another integration.",
                        "menu_options": {
                            "stop_watching": "Stop watching {name} (devices and batteries)",
                            "keep_watching": "Keep watching {name} (don't ask again)",
                        },
                    }
                },
                "abort": {"failed": "Couldn't change it: {error}"},
            },
        },
    },
    "services": {
        "acknowledge_incident": {
            "name": "Acknowledge incident",
            "description": "Acknowledges an open WatchFor incident so escalation stops.",
            "fields": {
                "incident_id": incident_field,
                "device_id": device_field,
                **entry_fields,
            },
        },
        "resolve_incident": {
            "name": "Resolve incident",
            "description": "Resolves a WatchFor incident.",
            "fields": {
                "incident_id": incident_field,
                "device_id": device_field,
                **entry_fields,
            },
        },
        "pause_monitor": {
            "name": "Pause monitor",
            "description": "Pauses a WatchFor monitor (closes its open incidents).",
            "fields": {
                "device_id": device_field,
                "monitor_id": monitor_id_field,
                **entry_fields,
            },
        },
        "resume_monitor": {
            "name": "Resume monitor",
            "description": "Resumes a paused WatchFor monitor and runs a check.",
            "fields": {
                "device_id": device_field,
                "monitor_id": monitor_id_field,
                **entry_fields,
            },
        },
        "check_now": {
            "name": "Check now",
            "description": "Runs one immediate check of a WatchFor monitor.",
            "fields": {
                "device_id": device_field,
                "monitor_id": monitor_id_field,
                **entry_fields,
            },
        },
        "start_maintenance": {
            "name": "Start maintenance",
            "description": "Silences WatchFor alerts for a while, e.g. while you work on the network.",
            "fields": {
                "duration": {
                    "name": "Duration",
                    "description": "Minutes (5 to 43200).",
                },
                "name": {"name": "Name", "description": "Shown in WatchFor."},
                "device_id": {
                    "name": "Monitors",
                    "description": "Leave empty for every monitor shown in Home Assistant.",
                },
                **entry_fields,
            },
        },
        "complete_maintenance": {
            "name": "End maintenance",
            "description": "Ends maintenance started from Home Assistant now.",
            "fields": {
                "window_id": {
                    "name": "Maintenance window ID",
                    "description": "Leave empty to end every maintenance started from this Home Assistant.",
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
        "title": "“{name}” is no longer in Home Assistant",
        "description": "“{watch}” watched **{name}** (`{entity_id}`). It was deleted, renamed or re-paired, so WatchFor stopped checking it.\n\nWhat should the watch do?",
        "menu_options": {
            "use_suggestion": "Use {suggestion} instead",
            "replace": "Replace it with another sensor…",
            "remove": "Remove it from this watch",
            "wait": "Wait for a sensor",
        },
        "menu_option_descriptions": {
            "use_suggestion": "{suggestion_id} looks like the same sensor, re-paired or added recently.",
            "replace": "Pick the sensor that takes its place.",
            "remove": "The watch keeps checking its other sensors. If none is left, it waits for one.",
            "wait": "Keep the watch quiet until a new sensor is picked or the same one comes back. Its WatchFor monitor is paused, its history kept.",
        },
    },
    "replace": {
        "title": "Replace “{name}”",
        "description": "Pick the sensor “{watch}” watches instead of {name}. Sensors of the same kind are offered; the best match is filled in.",
        "data": {"replacement": "New sensor"},
    },
}
sensor_aborts = {
    "nothing_gone": "Nothing to fix: the sensors are back, or the watch changed.",
    "failed": "Couldn't change the watch: {error}",
}
z2m_flow = {
    "step": {
        "init": {
            "title": "Turn on Availability in Zigbee2MQTT?",
            "description": "Zigbee2MQTT doesn't report when a battery sensor goes silent, so a dead leak sensor would still look OK. {count} of your sensors depend on this.\n\nTurn on Availability?",
            "menu_options": {
                "turn_on": "Turn on",
                "in_z2m": "I'll do it in Zigbee2MQTT",
                "not_now": "Not now",
            },
        },
        "turn_on": {
            "title": "Turn on Availability",
            "description": "WatchFor asks Zigbee2MQTT to turn on Availability. Then a device that stops reporting shows as unavailable, and your watches notice it.\n\n- Battery devices that check in rarely may show as offline after about {hours} hours. You can change that time in Zigbee2MQTT (Settings › Availability).\n- Zigbee2MQTT needs a restart for this to take effect.",
        },
        "restart": {
            "title": "Restart Zigbee2MQTT?",
            "description": "Zigbee2MQTT needs a restart for Availability to take effect (about 30 s without Zigbee). WatchFor treats it as planned: no alerts, no announcements.",
            "menu_options": {"restart_now": "Restart now", "later": "Later"},
        },
    },
    "abort": {
        "z2m_unknown": "Zigbee2MQTT isn't reachable from Home Assistant right now. Try again once it runs.",
        "z2m_failed": "Zigbee2MQTT didn't accept it: {error}",
        "z2m_restart_later": "Availability is turned on and takes effect when Zigbee2MQTT restarts.",
        "z2m_in_z2m": "Open Zigbee2MQTT ([{url}]({url})) › Settings › Availability, and turn it on. This notice goes away once it is on.",
        "z2m_in_z2m_no_link": "Open Zigbee2MQTT › Settings › Availability, and turn it on. This notice goes away once it is on.",
        "z2m_not_now": "OK, not now. WatchFor won't bring it up again.",
    },
}

S["options"]["step"]["init"]["menu_options"]["gone"] = "When sensors disappear"
S["options"]["step"]["init"]["menu_option_descriptions"]["gone"] = (
    "What a watch does when a sensor is deleted, renamed or re-paired."
)
S["options"]["step"]["gone"] = {
    "title": "When sensors disappear",
    "description": 'A sensor can leave Home Assistant: a device removed, an integration replaced (ZHA → Zigbee2MQTT), an entity renamed. A renamed one is followed by itself; for the others you choose here.\n\nAn incident works as a to-do: it stays open until you replace the sensor, remove it from the watch or let the watch wait for a sensor. Resolving it in WatchFor counts as "wait for a sensor": the watch then waits, quietly, with its WatchFor monitor paused. With "notification only" the watch waits for a sensor at once, and Repairs asks you what to do.',
    "data": {
        "gone_all": "Every sensor of a watch is gone",
        "gone_some": "Some sensors of a watch are gone",
        "gone_new_sensor": "A waiting watch finds the same sensor again",
    },
    "data_description": {
        "gone_all": "The watch protects nothing until you act. A warning incident is visible in WatchFor and doesn't count against uptime; a removed sensor is never announced on a speaker.",
        "gone_some": "The watch keeps checking the others.",
        "gone_new_sensor": "The same device re-paired (same Zigbee or network address).",
    },
}
S["options"]["step"]["watch_details"]["data"]["gone_action"] = (
    "If every sensor of this watch is gone"
)
S["options"]["step"]["watch_details"]["data_description"]["gone_action"] = (
    "For example Critical for your only smoke detector."
)
S["options"]["step"].update(sensor_steps)
S["options"]["abort"].update(sensor_aborts)
S["selector"]["watch_action"]["options"]["fix_sensors"] = "Fix missing sensors"
S["selector"]["gone_all"] = {
    "options": {
        "critical": "Critical incident",
        "warning": "Warning incident",
        "notify": "Home Assistant notification only",
    }
}
S["selector"]["gone_some"] = {
    "options": {
        "notice": "A notice on the watch and in Repairs",
        "warning": "Warning incident",
    }
}
S["selector"]["gone_new_sensor"] = {
    "options": {"ask": "Ask me", "auto": "Use it automatically"}
}
S["selector"]["gone_action"] = {
    "options": {
        "default": "As set in “When sensors disappear”",
        "critical": "Critical incident",
        "warning": "Warning incident",
        "notify": "Home Assistant notification only",
    }
}
S["issues"]["heartbeat_missing"]["fix_flow"]["step"]["init"] = {
    "title": "The WatchFor monitor of “{watch}” was deleted",
    "description": "The WatchFor monitor behind “{watch}” no longer exists, so this watch can't alert.",
    "menu_options": {
        "confirm": "Create the monitor again",
        "remove_watch": "Remove the watch",
    },
}
S["issues"]["watch_sensors_gone"] = {
    "title": "{watch}: “{entities}” is no longer in Home Assistant",
    "fix_flow": {"step": dict(sensor_steps), "abort": dict(sensor_aborts)},
}
S["issues"]["watch_sensors_gone_many"] = {
    "title": "{watch}: {count} sensors are no longer in Home Assistant",
    "fix_flow": {"step": dict(sensor_steps), "abort": dict(sensor_aborts)},
}
S["issues"]["watch_waiting"] = {
    "title": "{watch} is waiting for a sensor",
    "fix_flow": {
        "step": {
            "init": {
                "title": "{watch} is waiting for a sensor",
                "description": "Every sensor of “{watch}” left Home Assistant, so it waits for a sensor: nothing is checked, its WatchFor monitor is paused and its history kept.",
                "menu_options": {
                    "pick": "Pick a sensor…",
                    "keep_waiting": "Keep waiting (no more reminders)",
                    "remove_delete": S["selector"]["watch_action"]["options"][
                        "remove_delete"
                    ],
                    "remove_pause": S["selector"]["watch_action"]["options"][
                        "remove_pause"
                    ],
                },
                "menu_option_descriptions": {
                    "pick": "The watch checks it from now on; its WatchFor monitor is resumed.",
                    "keep_waiting": "For when you'll pair a new sensor later.",
                },
            },
            "pick": {
                "title": "Pick a sensor for {watch}",
                "description": "Sensors of the same kind are offered.",
                "data": {"replacement": "Sensor"},
            },
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["sensors_moved"] = {
    "title": "{count} sensors from {from} are gone. Moved to {to}?",
    "fix_flow": {
        "step": {
            "init": {
                "title": "{count} sensors from {from} are gone",
                "description": "Looks like you moved them to {to}. WatchFor found the same device for {matched} of them:\n\n{rows}\n\nUse these, go through them one by one, or let the watches wait for sensors.",
                "menu_options": {
                    "use_matches": "Use the matches (the others wait)",
                    "one_by_one": "One by one…",
                    "wait_all": "Wait for sensors",
                },
            },
            **sensor_steps,
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["new_sensor"] = {
    "title": "“{watch}” can use {new} instead of {old}",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Use the new sensor?",
                "description": "`{entity_id}` looks like the same device the watch waits for. Use it? The watch starts checking it and its WatchFor monitor is resumed.",
            }
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["sensor_back"] = {
    "title": "“{watch}”: {old} is back in Home Assistant",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Check {old} again?",
                "description": "`{entity_id}` is the very sensor this watch waits for, back in Home Assistant. Check it again? The watch starts checking it and its WatchFor monitor is resumed.",
            }
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["z2m_availability"] = {
    "title": "Zigbee2MQTT won't tell when a battery sensor goes silent",
    "fix_flow": z2m_flow,
}
S["issues"]["z2m_restart"] = {
    "title": "Zigbee2MQTT needs a restart for Availability to take effect",
    "fix_flow": z2m_flow,
}


# ---- 0.6.0: one home, one channel (onboarding, battery levels, homes) ----
S["config"]["step"]["watched"] = {
    "title": "Almost done",
    "description": "{headline} What's watched:\n{watched}\n\n{recipient}\n\n{result}\n\nEverything below is optional; you can change it later in WatchFor.",
    "menu_options": {
        "test_alert": "Send me a test alert",
        "telegram": "Get alerts in Telegram",
        "app": "Get alerts in the WatchFor app",
        "email": "Get alerts by email",
        "finish": "Finish setup",
    },
    "menu_option_descriptions": {
        "test_alert": "It goes out now, the same way a real alert would.",
        "telegram": "Opens the WatchFor bot: press Start, then come back.",
        "app": "Push alerts on your phone.",
        "email": "To the email address of your WatchFor account.",
        "finish": "The home shows up in WatchFor within seconds.",
    },
}
S["config"]["step"]["app"] = {
    "title": "WatchFor app",
    "description": "1. Install the app: [Google Play]({play_url}){qr}\n\nSign in with your WatchFor account and alerts for this home arrive as push notifications. Press **Submit** to go back.",
}
S["config"]["progress"]["telegram"] = (
    "Open [the WatchFor bot in Telegram]({link}) on your phone or computer and press **Start**. This window moves on by itself once Telegram is connected (up to 5 minutes)."
)
S["config"]["create_entry"]["created_home_more"] = (
    "WatchFor now watches **{home}** as one home: one connection and one report for every watch. [Open the home in WatchFor]({home_url}).\n\nAlso created:\n{created}\n\nAlerts are sent by WatchFor itself, so they still arrive when the power or the internet at home is down. [What leaves your home]({privacy_url}).\n\nIf Home Assistant now asks you to name devices and pick areas, you can just press **Skip and finish**."
)
S["config"]["create_entry"]["created_home"] = (
    "WatchFor now watches **{home}** as one home: one connection and one report for every watch. [Open the home in WatchFor]({home_url}).\n\nAlerts are sent by WatchFor itself, so they still arrive when the power or the internet at home is down. [What leaves your home]({privacy_url}).\n\nIf Home Assistant now asks you to name devices and pick areas, you can just press **Skip and finish**."
)
S["config"]["step"]["telegram"] = {"title": "Connect Telegram"}
S["options"]["step"]["advanced"]["data"]["battery_critical"] = "Critical battery limit"
S["options"]["step"]["advanced"]["data"]["battery_critical_safety"] = (
    "Critical limit for safety sensors"
)
S["options"]["step"]["advanced"]["data_description"]["battery_threshold"] = (
    "A battery at or below this counts as low."
)
S["options"]["step"]["advanced"]["data_description"]["battery_critical"] = (
    "A battery at or below this is critical: WatchFor tells you at once. It can't be higher than the low limit."
)
S["options"]["step"]["advanced"]["data_description"]["battery_critical_safety"] = (
    "The same for batteries of leak, smoke, gas and door sensors that a Safety watch covers: they warn earlier."
)
S["options"]["error"]["critical_above_low"] = (
    "A critical limit can't be higher than the low battery limit."
)
S["options"]["error"]["safety_below_critical"] = (
    "The limit for safety sensors can't be lower than the critical limit."
)
S["options"]["step"]["advanced"]["description"] = "{home_note}"
S["options"]["step"]["gone"]["description"] += "\n\n{home_note}"
S["options"]["step"]["gone"]["data"]["new_safety_sensor"] = (
    "A new leak, smoke or door sensor is paired"
)
S["options"]["step"]["gone"]["data_description"]["new_safety_sensor"] = (
    "Add it to the Safety watch of its kind by itself, or ask in Repairs first."
)
S["selector"]["new_safety_sensor"] = {
    "options": {"auto": "Add it automatically", "ask": "Ask me first"}
}
S["config"]["step"]["privacy"] = {
    "title": "Sensor names in WatchFor?",
    "description": "WatchFor has to know when something is wrong. It doesn't have to know what your sensors are called. Choose what the reports to WatchFor contain ([what leaves your home]({privacy_url})).\n\nIn private mode an alert says “Water leak · 1 sensor reports a problem”, and you open Home Assistant to see which one. You can change this later under Configure › Advanced settings.",
    "menu_options": {
        "share_names": "Share sensor names (more useful alerts)",
        "private_names": "Private: names stay in Home Assistant",
    },
    "menu_option_descriptions": {
        "share_names": "Alerts name the sensor, room and battery level: “Kitchen leak: wet”.",
        "private_names": "Only problems and counts leave your home. Your own watches are called “Watch 1”, “Watch 2” …",
    },
}
S["options"]["step"]["advanced"]["data"]["private_mode"] = (
    "Private mode: names stay in Home Assistant"
)
S["options"]["step"]["advanced"]["data_description"]["private_mode"] = (
    "Reports send only problems and counts: no sensor, device or room names, no entity IDs, no battery percentages, and your own watches are called “Watch 1”, “Watch 2” … An alert then says “Water leak · 1 sensor reports a problem”, and you open Home Assistant to see which one."
)
S["issues"]["home_waiting_for_slot"] = {
    "title": "Your WatchFor home is waiting for a free slot",
    "description": "The WatchFor plan of {organization} has no free home slot, so WatchFor doesn't watch this home as one home yet. Watches that already had their own WatchFor monitor keep it until then. Free a slot or upgrade the plan; Home Assistant switches over by itself.",
}
S["issues"]["home_claim_blocked"] = {
    "title": "WatchFor couldn't group this home's watches yet",
    "description": "{reason}\n\nWatchFor changed nothing: each watch keeps its own WatchFor monitor and alerts as before. Check your homes in WatchFor ({url}); Home Assistant tries again every few hours.",
}
S["issues"]["home_unmerged"] = {
    "title": "This home is no longer one home in WatchFor",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Group the watches into one home again?",
                "description": "The home of {organization} is gone from WatchFor: it was split back into monitors per watch, or deleted. Split up, each watch reports to its own WatchFor monitor again. Deleted, nothing watches this home from outside until you group the watches again. Submit to make them one home again, or ignore this to keep things as they are.",
            }
        },
        "abort": {"failed": "Couldn't do it: {error}"},
    },
}
S["config"]["step"]["package"]["description"] = "\n".join(
    "{plan_line}" if "{free_slots}" in _line else _line
    for _line in S["config"]["step"]["package"]["description"].split("\n")
)
S["config"]["step"]["package"]["data_description"]["device_health"] = (
    "Alerts when devices drop off (unavailable for 15 min) or a battery is at 20 % or lower."
)
S["config"]["step"]["package"]["data_description"]["suggestions"] = (
    "Ready-made watches for sensors we found."
)
S["config"]["create_entry"]["created_waiting"] = (
    "Your plan's homes are all in use, so for now each watch has its own WatchFor monitor, as before:\n{created}\n\nAs soon as a home is free (remove one in WatchFor › Homes, or move to a bigger plan), they become one home by themselves. Until then a note in Settings › Repairs says so. [What leaves your home]({privacy_url}).\n\nIf Home Assistant now asks you to name devices and pick areas, you can just press **Skip and finish**."
)
S["config"]["create_entry"]["created_home_paused"] = (
    "**{home}** is in WatchFor, but the home is **paused** there: no alerts go out until you resume it ([open the home]({home_url})). Settings › Repairs reminds you until then.\n\n[What leaves your home]({privacy_url}).\n\nIf Home Assistant now asks you to name devices and pick areas, you can just press **Skip and finish**."
)
S["config"]["error"]["homes_busy"] = (
    "WatchFor is busy right now (too many requests). Wait a moment and press Submit again: nothing was set up twice."
)
S["issues"]["home_paused"] = {
    "title": "Your WatchFor home is paused",
    "description": "The home of {organization} is paused in WatchFor, so no alerts go out for it, not even when Home Assistant goes offline. Home Assistant keeps reporting. Resume it in WatchFor ([open the home]({url})); its history and settings are kept.",
}
S["issues"]["home_too_many_checks"] = {
    "title": "More than 64 checks for one home",
    "description": "A WatchFor home reports at most {limit} checks, and this one has {count}. The first {limit} go in the home's report; the other {left} keep their own WatchFor monitor if they had one, and otherwise aren't watched from outside. Remove a few watches under Configure to bring everything into the home.",
}
S["issues"]["new_safety_sensor"] = {
    "title": "New sensor: {sensor} — watch it in “{watch}”?",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Watch {sensor}?",
                "description": "`{entity_id}` was just paired and looks like the sensors of the Safety watch “{watch}”. Submit to add it to that watch, or ignore this to leave it out.",
            }
        },
        "abort": {
            "failed": "Couldn't do it: {error}",
            "nothing_new": "That sensor or watch is no longer there.",
        },
    },
}

# 0.6.7: Repairs notes when WatchFor's answer or address can't be used.
S["issues"]["metrics_unavailable"] = {
    "title": "Uptime numbers from WatchFor can't be read",
    "description": (
        "Home Assistant couldn't read the uptime, response-time and expiry numbers of {organization} from WatchFor: {error}\n\nEverything else keeps working, and those numbers stay as they were last read. Home Assistant tries again every 5 minutes; this note goes away when it works."
    ),
}
S["issues"]["ping_refused"] = {
    "title": "Home Assistant stopped sending heartbeats to WatchFor",
    "description": (
        "WatchFor gave {organization} a heartbeat address that isn't on the WatchFor server this integration is set up with ({server}), so Home Assistant sent nothing there. Until that is fixed, WatchFor gets no heartbeat or report from this home and may alert that it is offline.\n\nIf {server} is the right server, remove the WatchFor integration and add it again, so WatchFor hands out a new address. This note goes away as soon as a heartbeat goes out."
    ),
}
S["issues"]["screenshot_refused"] = {
    "title": "A screenshot from WatchFor was not loaded",
    "description": (
        "WatchFor gave Home Assistant a screenshot link for {monitor} that isn't on WatchFor's own storage ({host}), so Home Assistant didn't open it and keeps showing the last screenshot. This note goes away when a screenshot loads."
    ),
}
# 0.7: the sensors of the machine Home Assistant runs on.
S["entity"]["sensor"].update(
    {
        "host_cpu": {"name": "CPU"},
        "host_memory": {"name": "Memory"},
        "host_disk": {"name": "Disk"},
        "host_disk_free": {"name": "Free disk space"},
        "host_database": {"name": "Database size"},
    }
)

# 0.7.0: one mode. Home Assistant connects to WatchFor only as a home: no
# monitor per watch, no claim, nothing deleted or re-created per watch.
S["config"]["step"]["api_key"]["description"] = (
    "Create a key in WatchFor: [Settings → API keys]({keys_url}). {scopes}\n\nNo WatchFor account? [Create a free one]({signup_url})."
)
S["config"]["step"]["access"] = {
    "title": "What may Home Assistant change in WatchFor?",
    "description": "You can change this later under Configure (you sign in again).",
    "menu_options": {
        "access_write": "Read + write (recommended)",
        "access_home_only": "Read + this home only",
        "access_read": "Read only",
    },
    "menu_option_descriptions": {
        "access_write": "This home, your monitors, incidents and maintenance: acknowledge and pause from Home Assistant.",
        "access_home_only": "Least access: Home Assistant changes this home and nothing else. Acknowledge incidents and pause monitors in WatchFor.",
        "access_read": "Your monitors in Home Assistant, but no home in WatchFor: nothing watches this home from outside.",
    },
}
S["config"]["error"].pop("plan_limit")
for _key in ("created", "created_partial", "created_waiting"):
    S["config"]["create_entry"].pop(_key)
S["config"]["create_entry"]["created_no_home"] = (
    "WatchFor Homes isn't available for your organization yet, so WatchFor doesn't watch this home from outside yet. Your watches are checked in Home Assistant, and a note in Settings › Repairs says when this changes; Home Assistant asks WatchFor once a day.\n\nAlso created:\n{created}\n\n[Open WatchFor]({dashboard_url}). [What leaves your home]({privacy_url}).\n\nIf Home Assistant now asks you to name devices and pick areas, you can just press **Skip and finish**."
)
S["config"]["create_entry"]["created_read_only"] = (
    "Your WatchFor monitors are now in Home Assistant. With a read-only connection WatchFor doesn't watch this home from outside.\n\n[Open WatchFor]({dashboard_url}). [What leaves your home]({privacy_url}).\n\nIf Home Assistant now asks you to name devices and pick areas, you can just press **Skip and finish**."
)
S["config"]["step"]["reauth_confirm"]["description"] = (
    "The WatchFor sign-in for {organization} has expired. Sign in again to keep the monitors in Home Assistant up to date. (Home Assistant kept reporting to WatchFor meanwhile.)"
)
for _key in ("watch_confirm", "watch_confirm_private"):
    S["options"]["step"][_key]["description"] = S["options"]["step"][_key][
        "description"
    ].replace(
        "Saving creates one WatchFor monitor.",
        "Saving adds it to this home's checks in WatchFor.",
    )
S["options"]["step"]["presets"]["data"].pop("remove_mode")
S["options"]["step"]["presets"]["data_description"].pop("remove_mode")
for _key in ("silence_minutes",):
    S["options"]["step"]["advanced"]["data"].pop(_key)
    S["options"]["step"]["advanced"]["data_description"].pop(_key)
S["options"]["step"]["advanced"]["data_description"]["extra_tags"] = (
    "Added to the from-outside checks this Home Assistant creates, e.g. to group several homes."
)
S["options"]["step"]["advanced"]["data_description"]["remove_mode"] = (
    "What happens to this home and the from-outside checks in WatchFor."
)
S["options"]["step"]["gone"]["description"] = (
    'A sensor can leave Home Assistant: a device removed, an integration replaced (ZHA → Zigbee2MQTT), an entity renamed. A renamed one is followed by itself; for the others you choose here.\n\nThe home\'s report says which sensors are gone until you replace the sensor, remove it from the watch or let the watch wait for a sensor (its check is then paused in WatchFor, its history kept). With "notification only" the watch waits for a sensor at once, and Repairs asks you what to do.\n\n{home_note}'
)
S["options"]["step"]["init"]["menu_options"]["access"] = "Access"
S["options"]["step"]["init"]["menu_option_descriptions"]["access"] = (
    "What Home Assistant may change in WatchFor: read + write, this home only, or read only."
)
S["options"]["step"]["access"] = {
    "title": "Access",
    "description": "Now: **{current}**. To change it, sign in to WatchFor again and pick the access there. Submit to start.",
}
S["options"]["abort"]["reauth_started"] = (
    "Home Assistant asks you to sign in to WatchFor again: open the notification in Settings."
)
S["options"]["error"].pop("plan_limit")
S["options"]["error"].pop("forbidden")
S["options"]["error"].pop("cannot_connect")
S["selector"]["watch_action"]["options"] = {
    "edit": "Edit",
    "fix_sensors": "Fix missing sensors",
    "remove": "Remove",
}
S["selector"]["remove_mode"]["options"] = {
    "delete": "Delete the home and the checks it created",
    "pause": "Pause the home (keep history)",
    "keep": "Keep them running",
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
    "Every sensor of “{watch}” left Home Assistant, so it waits for a sensor: nothing is checked, its check is paused in WatchFor and its history kept."
)
_waiting["menu_options"] = {
    "pick": "Pick a sensor…",
    "keep_waiting": "Keep waiting (no more reminders)",
    "remove": "Remove the watch",
}
_waiting["menu_option_descriptions"]["pick"] = (
    "The watch checks it from now on; its check in WatchFor goes on."
)
for _key in ("new_sensor", "sensor_back"):
    _init = S["issues"][_key]["fix_flow"]["step"]["init"]
    _init["description"] = _init["description"].replace(
        "its WatchFor monitor is resumed.", "its check in WatchFor goes on."
    )
S["issues"]["home_waiting_for_slot"] = {
    "title": "Your WatchFor home is waiting for a free slot",
    "description": "The WatchFor plan of {organization} has no free home slot, so WatchFor doesn't watch this home yet. Free a slot or upgrade the plan; the home starts by itself.",
}
S["issues"]["home_unmerged"] = {
    "title": "This home was removed from WatchFor",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Add this home to WatchFor again?",
                "description": "The home of {organization} was removed from WatchFor, so nothing watches it from outside. Submit to add it again, or ignore this to leave it out.",
            }
        },
        "abort": {"failed": "Couldn't do it: {error}"},
    },
}
S["issues"]["home_too_many_checks"] = {
    "title": "{count} watches aren't sent to WatchFor",
    "description": "A WatchFor home has at most {limit} checks. These watches are over the limit and aren't sent to WatchFor, so nothing watches them from outside: {watches}.\n\nRemove or combine watches under Configure to send them.",
}
S["issues"]["homes_unavailable"] = {
    "title": "WatchFor Homes isn't available for your organization yet",
    "description": "WatchFor Homes isn't available for {organization} yet, so WatchFor doesn't watch this home from outside. Your watches are still checked in Home Assistant, and your monitors keep working.\n\nStay on WatchFor for Home Assistant 0.6.x until it is. Home Assistant asks WatchFor again once a day; this note goes away when the home is set up.",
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
    "title": "WatchFor Homes isn't available for your organization yet",
    "description": "WatchFor Homes isn't available for {organization} yet, so WatchFor won't alert you about these watches. Stay on 0.6.x until it is — 0.7.0 stops the old per-watch monitors and they would alert.\n\nYour watches are still checked in Home Assistant and your monitors keep working. Home Assistant asks WatchFor again once a day; this note goes away when the home is set up.",
}
S["config"]["create_entry"]["created_no_home"] = (
    "WatchFor Homes isn't available for your organization yet, so WatchFor won't alert you about these watches. Stay on 0.6.x until it is — 0.7.0 stops the old per-watch monitors and they would alert. A note in Settings › Repairs says when this changes.\n\nAlso created:\n{created}\n\n[Open WatchFor]({dashboard_url}). [What leaves your home]({privacy_url}).\n\nIf Home Assistant now asks you to name devices and pick areas, you can just press **Skip and finish**."
)
S["issues"]["home_blocked"] = {
    "title": "This WatchFor connection can't add this home",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Reconnect to WatchFor?",
                "description": 'WatchFor refused to add the home of {organization}: {reason}\n\nThat happens with the sign-in of a member who isn\'t an owner or admin, a read-only key, or a "this home only" key made for another Home Assistant. Submit to sign in again (or paste a new key) as an owner or admin. Home Assistant also asks again once a day.',
            }
        },
        "abort": {"failed": "Couldn't do it: {error}"},
    },
}
S["config"]["error"]["home_refused"] = (
    "WatchFor refused to add this home: this sign-in or key can't add homes (a member who isn't an owner or admin, a read-only key, or a \"this home only\" key made for another Home Assistant). Use an owner's or admin's sign-in, or a new key."
)

# 0.7.0 QA: Homes availability told before the questions (a new install never
# hears about 0.6.x), a refusal at setup with WatchFor's reason and two ways
# on, a reconnect from Repairs that says why (never "expired").
S["config"]["step"]["homes_unavailable"] = {
    "title": "WatchFor Homes isn't available yet",
    "description": "WatchFor Homes isn't available for {organization} yet — your watches still work in Home Assistant, but WatchFor can't alert you about them.\n\nYou can finish the setup now: Home Assistant asks WatchFor once a day and adds this home when Homes is available.",
}
S["config"]["step"]["home_refused"] = {
    "title": "WatchFor can't add this home",
    "description": 'WatchFor refused to add this home: {reason}\n\nThat happens with the sign-in of a member who isn\'t an owner or admin, a read-only key, or a "this home only" key made for another Home Assistant.',
    "menu_options": {
        "refused_finish": "Finish without a home (Settings › Repairs offers to reconnect)",
        "refused_back": "Go back and connect as an owner or admin",
    },
}
S["config"]["step"]["reauth_home"] = {
    "title": "Reconnect so WatchFor can add this home",
    "description": "WatchFor refused to add the home of {organization}: {reason}\n\nSign in again as an owner or admin of the organization, or paste a read + write key. Your watches keep working in Home Assistant meanwhile.",
}
_tail = S["config"]["create_entry"]["created_no_home"].split("\n\n", 1)[1]
S["config"]["create_entry"]["created_no_home"] = (
    "WatchFor Homes isn't available for your organization yet — your watches still work in Home Assistant, but WatchFor can't alert you about them. Home Assistant asks WatchFor once a day and adds this home when Homes is available; a note in Settings › Repairs says so meanwhile."
    + "\n\n"
    + _tail
)
S["config"]["create_entry"]["created_home_blocked"] = (
    "This home isn't in WatchFor: WatchFor refused to add it ({reason}). Your watches still work in Home Assistant, but WatchFor can't alert you about them. Settings › Repairs offers to reconnect as an owner or admin; Home Assistant also asks again once a day."
    + "\n\n"
    + _tail
)
S["config"]["error"].pop("home_refused")
S["issues"]["homes_unavailable_new"] = {
    "title": "WatchFor Homes isn't available for your organization yet",
    "description": "WatchFor Homes isn't available for {organization} yet — your watches still work in Home Assistant, but WatchFor can't alert you about them.\n\nHome Assistant asks WatchFor again once a day; this note goes away when the home is set up.",
}
S["issues"]["home_blocked"]["fix_flow"]["abort"]["reconnect_started"] = (
    "Reconnect so WatchFor can add this home: open [WatchFor in Settings › Devices & services]({url}) and finish the reconnect there. This note goes away once the home is added."
)

# QA batch 2: Repairs' own Ignore (in the note's menu) is named, never a
# button this dialog doesn't have.
S["issues"]["home_unmerged"]["fix_flow"]["step"]["init"]["description"] = (
    "The home of {organization} was removed from WatchFor, so nothing watches it from outside. Submit to add it again. To leave it out, close this and choose **Ignore** in this note's ⋮ menu in Settings › Repairs."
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
    + "Paste a read + write API key of an owner or admin of the organization. Home Assistant then asks WatchFor again at once.",
    "data": {"api_key": S["config"]["step"]["api_key"]["data"]["api_key"]},
}
_flow["error"] = {
    "invalid_auth": S["config"]["error"]["invalid_auth"],
    "cannot_connect": S["config"]["error"]["cannot_connect"],
    "wrong_organization": S["config"]["abort"]["wrong_organization"],
    "read_only": "That key can only read. Make a read + write key as an owner or admin.",
}
_flow["abort"].pop("reconnect_started")
_flow["abort"]["reconnect_reconfigure"] = (
    "Reconnect so WatchFor can add this home: open [WatchFor in Settings › Devices & services]({url}), choose ⋮ › **Reconfigure** and sign in as an owner or admin of the organization."
)
S["config"]["step"].pop("reauth_home")

# 0.7.1: one set of checks for a watch (Configure and the dashboard's editor).
S["options"]["error"]["value_number"] = "Enter a number, like 20 or 4.5."
S["options"]["error"]["value_required"] = "Fill this in."
S["options"]["error"]["too_long"] = "That's too long. Shorten it."

# 0.7.3: WatchFor no longer adds a dashboard itself (HACS review). Setup says
# how to add it, in Home Assistant's own words for the buttons.
_DASHBOARD_TIP = "**Your WatchFor dashboard:** open [Settings › Dashboards](/config/lovelace/dashboards), press **Add dashboard**, pick **WatchFor** and press **Create**. It builds itself from this home."
for _step in (S["config"]["step"]["package"], S["options"]["step"]["monitors"]):
    _step["data"].pop("sidebar_dashboard")
    _step["data_description"].pop("sidebar_dashboard")
S["options"]["step"]["init"]["menu_option_descriptions"]["monitors"] = (
    "Which WatchFor monitors become devices here."
)
_visible = S["options"]["step"]["monitors"]["data_description"]
assert "the sidebar dashboard" in _visible["monitors_visible_to"]
_visible["monitors_visible_to"] = _visible["monitors_visible_to"].replace(
    "the sidebar dashboard", "the WatchFor dashboard"
)
for _key, _text in S["config"]["create_entry"].items():
    _head, _sep, _rest = _text.partition("\n\n")
    S["config"]["create_entry"][_key] = _head + "\n\n" + _DASHBOARD_TIP + _sep + _rest

if __name__ == "__main__":
    for _sensor in S["entity"]["sensor"].values():
        _sensor.pop("unit_of_measurement", None)
    text = json.dumps(S, indent=2, ensure_ascii=False) + "\n"
    (ROOT / "strings.json").write_text(text)
    (ROOT / "translations").mkdir(exist_ok=True)
    (ROOT / "translations" / "en.json").write_text(text)
    print("ok", len(text))
