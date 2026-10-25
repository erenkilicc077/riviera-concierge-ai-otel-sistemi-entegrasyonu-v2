"""Build a credential-free import template using n8n's documented node shapes."""
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "@n8n/n8n-nodes-langchain."
BASE = "http://riviera-api:8000"
SID = "$('When chat message received').first().json.sessionId"


def node(name, type_name, version, position, parameters):
    return {"id": str(uuid5(NAMESPACE_URL, "riviera-concierge/v2/" + name)), "name": name,
            "type": type_name, "typeVersion": version, "position": position, "parameters": parameters}


def ai(key, description, kind="string"):
    return "$fromAI(" + ", ".join(json.dumps(x) for x in (key, description, kind)) + ")"


def body_expression(fields):
    fields = {"session_id": SID, **fields}
    return "={{ JSON.stringify({ " + ", ".join(json.dumps(k) + ": " + v for k, v in fields.items()) + " }) }}"


def http_tool(name, description, path, position, fields=None):
    params = {"toolDescription": description, "method": "GET" if fields is None else "POST", "url": BASE + path,
              "options": {"timeout": 10000, "response": {"response": {"neverError": True, "responseFormat": "json"}}}}
    if fields is not None:
        params.update({"sendBody": True, "specifyBody": "json", "jsonBody": body_expression(fields)})
    return node(name, "n8n-nodes-base.httpRequestTool", 4.3, position, params)


def build():
    nodes = [
        node("When chat message received", PREFIX + "chatTrigger", 1.1, [0, 0], {"public": False, "options": {}}),
        node("Riviera Concierge", PREFIX + "agent", 2.2, [280, 0],
             {"promptType": "auto", "options": {"systemMessage": (ROOT / "docs/SYSTEM_PROMPT.txt").read_text(encoding="utf-8"),
                                                   "maxIterations": 8}}),
        node("NVIDIA Nemotron", PREFIX + "lmChatNvidia", 1, [0, 280],
             {"authentication": "cloud", "model": "nvidia/nemotron-3.5-lightning-30b-a3b", "options": {"maxTokens": 8192, "timeout": 120000}}),
        node("Conversation Memory", PREFIX + "memoryBufferWindow", 1.3, [220, 280],
             {"sessionIdType": "customKey", "sessionKey": "={{ " + SID + " }}", "contextWindowLength": 10}),
        http_tool("Hotel_Info", "Get synthetic hotel facts, room types, request rules and today's Istanbul date. Null means unknown.", "/hotel", [440, 280]),
        http_tool("Check_Availability", "Get actual demo availability and server-priced 20-minute quotes. First collect complete dates including year and 1-4 guests. Single room only. This does not hold a room.",
                  "/availability", [660, 280], {
                      "check_in": ai("check_in", "Guest-confirmed arrival date YYYY-MM-DD including year. Ask if missing or ambiguous."),
                      "check_out": ai("check_out", "Guest-confirmed departure date YYYY-MM-DD including year."),
                      "guests": ai("guests", "Total people in one room, integer 1-4. Ask if missing.", "number")}),
        http_tool("Create_Demo_Request", "Save a non-binding demo inquiry ONLY after the guest explicitly confirms the summarized quote and gives a demo alias. Use a returned quote_id. No inventory, payment or real hotel reservation. Retries for the same quote and alias are idempotent.",
                  "/requests", [880, 280], {
                      "quote_id": ai("quote_id", "Exact Q- identifier from the selected availability quote; never invent."),
                      "guest_alias": ai("guest_alias", "Guest-supplied demo nickname, 1-60 characters, no real contact data."),
                      "confirmed": ai("confirmed", "true only after explicit guest approval of the specific summary and non-binding demo save; otherwise do not call this tool.", "boolean")}),
        http_tool("Get_Demo_Request", "Read the actual current status of a returned RIV- request ID for this chat. pending_review_demo waits for staff; approved_demo/rejected_demo are local staff review outcomes, never real hotel bookings. Only staff can decide; you cannot approve or reject.", "/requests/", [1100, 280]),
        node("Calculator", PREFIX + "toolCalculator", 1, [1320, 280], {}),
    ]
    nodes[0]["webhookId"] = str(uuid5(NAMESPACE_URL, "riviera-concierge/v2/chat"))
    status = next(n for n in nodes if n["name"] == "Get_Demo_Request")["parameters"]
    status["url"] = "={{ '" + BASE + "/requests/' + encodeURIComponent(" + ai("request_id", "Exact RIV- identifier returned by the creation tool.") + ") }}"
    status.update({"sendQuery": True, "queryParameters": {"parameters": [{"name": "session_id", "value": "={{ " + SID + " }}"}]}})
    connections = {"When chat message received": {"main": [[{"node": "Riviera Concierge", "type": "main", "index": 0}]]}}
    for n in nodes[2:]:
        connection = "ai_languageModel" if n["name"] == "NVIDIA Nemotron" else "ai_memory" if n["name"] == "Conversation Memory" else "ai_tool"
        connections[n["name"]] = {connection: [[{"node": "Riviera Concierge", "type": connection, "index": 0}]]}
    return {"name": "Riviera Concierge AI v2 - Reception Review", "nodes": nodes, "connections": connections,
            "active": False, "pinData": {}, "settings": {"executionOrder": "v1", "timezone": "Europe/Istanbul"},
            "meta": {"templateCredsSetupCompleted": False}}


if __name__ == "__main__":
    destination = ROOT / "workflows/riviera-concierge-nvidia.json"
    destination.write_text(json.dumps(build(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(destination)
