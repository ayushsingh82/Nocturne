"""Amazon Bedrock AgentCore Runtime entrypoint.

Deploy with the AgentCore CLI (see README). AgentCore invokes `handler` with a JSON payload:
  {"action": "ingest", "alert": {...}}   -> runs triage..proposal, returns the incident awaiting approval
  {"action": "approve", "incident_id": "...", "approver": "..."}
  {"action": "reject",  "incident_id": "...", "approver": "...", "reason": "..."}
"""
import pathlib
import sys

# Works from a plain source checkout / direct-code-deploy zip (src/ next to this file) as well as when pip-installed.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / "src"))

from bedrock_agentcore.runtime import BedrockAgentCoreApp
from pydantic import ValidationError

from noc.config import Settings
from noc.models import Alert
from noc.seed import seed_customers
from noc.store_factory import make_store
from noc.targets.factory import make_target
from noc.workflow import Workflow

settings = Settings()
store = make_store(settings)
seed_customers(store)
workflow = Workflow(settings, store, make_target(settings, store))  # NOC_TARGET=aws for the real target

app = BedrockAgentCoreApp()


@app.entrypoint
def handler(payload: dict) -> dict:
    """Never raises on bad input: returns {"error": ...} so a caller (or a model) can correct the request."""
    action = payload.get("action", "ingest")
    try:
        if action == "ingest":
            if "alert" not in payload:
                return {"error": "ingest needs an 'alert' object"}
            inc = workflow.ingest(Alert.model_validate(payload["alert"]))
            inc = workflow.run(inc.id)
        elif action in ("approve", "reject"):
            missing = [k for k in ("incident_id", "approver") if not payload.get(k)]
            if missing:
                return {"error": f"{action} needs {', '.join(missing)}"}
            inc = (workflow.approve(payload["incident_id"], payload["approver"]) if action == "approve"
                   else workflow.reject(payload["incident_id"], payload["approver"], payload.get("reason", "")))
        else:
            return {"error": f"unknown action '{action}'"}
    except ValidationError as e:
        return {"error": "invalid alert", "details": [f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors()[:5]]}
    except KeyError as e:
        return {"error": f"incident {e} not found"}
    except ValueError as e:
        return {"error": str(e)}
    return inc.model_dump(mode="json")


if __name__ == "__main__":
    app.run()
