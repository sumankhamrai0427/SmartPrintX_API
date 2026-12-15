from flask import g, request
from schemas.printer_schema import (
    AgentHeartbeatSchema,
    AgentPrintersSyncSchema,
    AgentRegisterSchema,
    UpdatePrinterConfigSchema,
)
from services.printer_service import (
    create_pairing_token,
    list_store_agents,
    list_store_printers,
    process_heartbeat,
    register_agent,
    revoke_store_agent,
    rotate_agent_token,
    sync_agent_printers,
    update_printer_config,
)
from utils.response import error_response, success_response

_register_schema = AgentRegisterSchema()
_heartbeat_schema = AgentHeartbeatSchema()
_sync_schema = AgentPrintersSyncSchema()
_config_schema = UpdatePrinterConfigSchema()


# --- Store Admin Endpoints ---

def store_agents_list():
    return success_response(data=list_store_agents(g.store_id))


def store_agent_pairing():
    data = create_pairing_token(g.store_id, g.current_user.id)
    return success_response(data=data, message="Pairing code generated", status_code=201)


def store_agent_revoke(agent_id: int):
    data, err, code = revoke_store_agent(g.store_id, agent_id, g.current_user.id)
    if err:
        return error_response(err, code)
    return success_response(data=data, message="Agent revoked")


def store_printers_list():
    return success_response(data=list_store_printers(g.store_id))


def store_printer_config_update(printer_id: int):
    payload = _config_schema.load(request.get_json(silent=True) or {})
    data, err, code = update_printer_config(g.store_id, printer_id, g.current_user.id, payload)
    if err:
        return error_response(err, code)
    return success_response(data=data, message="Printer configuration updated")


# --- Windows Agent Endpoints ---

def agent_register():
    payload = _register_schema.load(request.get_json(silent=True) or {})
    data, err, code = register_agent(payload)
    if err:
        return error_response(err, code)
    return success_response(data=data, message="Agent registered", status_code=201)


def agent_heartbeat():
    payload = _heartbeat_schema.load(request.get_json(silent=True) or {})
    data = process_heartbeat(g.agent, payload)
    return success_response(data=data)


def agent_printers_sync():
    payload = _sync_schema.load(request.get_json(silent=True) or {})
    data = sync_agent_printers(g.agent, payload["printers"])
    return success_response(data=data, message="Printers synchronized")


def agent_token_rotate():
    raw_token = request.headers.get("Authorization", "")[7:].strip()
    data = rotate_agent_token(g.agent, raw_token)
    return success_response(data=data, message="Token rotated")
