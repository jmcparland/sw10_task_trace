import aio_trace.apps as apps
import aio_trace.tasks as tasks


def process_trigger(trigger):
    """Convert a trigger to a human-readable string."""
    match trigger:
        case {"cron": cron}:
            return f"cron: {cron}"
        case {"type": "recordSave", "initialSaveOnly": b}:
            return f"recordSave (initialSaveOnly: {b})"
        case _:
            return trigger


def process_condition(app_id, cond):
    """Convert a condition to a human-readable dict."""
    field_data = (
        apps.APP_MAP.get(app_id, {}).get("fields", {}).get(cond.get("fieldId"), {})
    )
    value = field_data.get("values", {}).get(cond.get("value"), None) or cond.get(
        "value"
    )

    return {
        "field": field_data.get("name", cond.get("fieldId")),
        "conditionType": cond.get("conditionType"),
        "value": value,
    }


def process_action(action):
    """Convert an action to a human-readable dict."""
    return {
        "node_name": action.get("name"),
        "task_name": tasks.TASK_MAP.get(action.get("taskId"), {}).get(
            "name", "Unknown"
        ),
    }


def simplify(task_report):
    """Simplify a task report for easier viewing."""
    s = {}

    s["id"] = task_report.get("id")
    s["name"] = task_report.get("name")
    s["disabled"] = task_report.get("disabled", False)
    s["action_type"] = task_report.get("action_type")
    s["application"] = task_report.get("application", {}).get("name", "None")

    # inputs
    new_inputs = {}
    for app_id, fields in task_report.get("inputs", {}).items():
        app_name = apps.APP_MAP.get(app_id, {}).get("name")
        new_fields = [
            apps.APP_MAP.get(app_id, {}).get("fields", {}).get(f, {}).get("name", f)
            for f in fields
        ]
        new_inputs[app_name] = new_fields
    # s["inputs"] = new_inputs

    # outputs
    new_outputs = {}
    for app_id, fields in task_report.get("outputs", {}).items():
        app_name = apps.APP_MAP.get(app_id, {}).get("name")
        new_fields = [
            apps.APP_MAP.get(app_id, {}).get("fields", {}).get(f, {}).get("name", f)
            for f in fields
        ]
        new_outputs[app_name] = new_fields
    # s["outputs"] = new_outputs

    s["io"] = {
        "inputs": new_inputs,
        "outputs": new_outputs,
    }

    # s["triggers"] = [
    new_triggers = [
        process_trigger(trigger) for trigger in task_report.get("triggers", [])
    ]

    new_buttons = []
    for button in task_report.get("buttons", []):
        app_name = apps.APP_MAP.get(button.get("app_id"), {}).get("name", "Unknown")
        new_buttons.append(f"{button.get('button_name')} (App: {app_name})")
    # s["buttons"] = new_buttons

    new_wfpaths = []
    for wf in task_report.get("workflow_paths", []):
        appid = wf.get("app_id")
        wfp = {
            "app_name": wf.get("app_name"),
            "path": {
                "conditions": [
                    process_condition(appid, c)
                    for c in wf.get("path", {}).get("conditions", [])
                ],
                "action": process_action(wf.get("path", {}).get("action", {})),
            },
        }
        new_wfpaths.append(wfp)
    # s["workflow_paths"] = new_wfpaths

    s["causes"] = {
        "triggers": new_triggers,
        "buttons": new_buttons,
        "workflow_paths": new_wfpaths,
        "widgets": task_report.get("widgets", []),
    }

    s["effects"] = {
        "imports": task_report.get("imports", []),
        "python_driver": task_report.get("python_driver", False),
        "uses_save": task_report.get("uses_save", False),
        "uses_patch": task_report.get("uses_patch", False),
        "uses_ApplicationId": task_report.get("uses_ApplicationId", False),
        "apps_in_script": task_report.get("apps_in_script", []),
        "apps_in_literals": task_report.get("apps_in_literals", []),
    }

    return s


# report = {
#     "id": task["id"],
#     "name": task["name"],
#     "disabled": task["disabled"],
#     "action_type": task.get("action", {}).get("type"),
#     "application": {},
#     "inputs": {},
#     "outputs": {},
#     "triggers": [],
#     "buttons": [],
#     "workflow_paths": [],
#     "imports": [],
#     "python_driver": False,
#     "uses_save": False,
#     "uses_patch": False,
#     "uses_ApplicationId": False,
#     "apps_in_script": [],
#     "apps_in_literals": [],
#     "widgets": [],
# }
