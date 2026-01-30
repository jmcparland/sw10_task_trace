"""Task-related analysis functions."""

# IGNORE: pylint use of global
# pylint: disable=W0603

import asyncio
from collections import defaultdict
import re
from aio_trace.core import fetch
from aio_trace import apps
from . import package_logger as logger

###########################################################################
# GLOBALS
###########################################################################

TASK_IDS = set()
TASK_NAMES = set()
TASK_MAP = {}


# TODO: The individual component logic probably should be refactored out (readability)
async def handle_taskl(session, taskl):
    """Process one task (input is light version)."""
    logger.info("Processing task id=%s name=%s", taskl["id"], taskl["name"])

    # fetch detailed task info
    task_id = taskl["id"]
    task = await fetch(session, f"/task/{task_id}")

    # base
    report = {
        "id": task["id"],
        "name": task["name"],
        "disabled": task["disabled"],
        "action_type": task.get("action", {}).get("type"),
        "application": {},
        "inputs": {},
        "outputs": {},
        "triggers": [],
        "buttons": [],
        "workflow_paths": [],
        "imports": [],
        "python_driver": False,
        "uses_save": False,
        "uses_patch": False,
        "uses_ApplicationId": False,
        "apps_in_script": [],
        "apps_in_literals": [],
        "widgets": [],
    }

    # associated with an app?
    if appid := task.get("applicationId"):

        report["application"] = {
            "id": appid,
            "name": apps.APP_MAP.get(appid, {}).get("name", "Unknown"),
        }

        # inputs under this app?
        input_fields = []
        apps_in_literals = set()
        task_inputs = task.get("inputMapping", [])
        for task_input in task_inputs:
            match task_input:

                case {"type": "record", "value": field_id}:
                    input_fields.append(field_id)

                case {"type": "literal", "value": value}:
                    if value in apps.APP_NAMES:
                        apps_in_literals.add(value)

                    elif value in apps.APP_IDS:
                        apps_in_literals.add(value)

        report["apps_in_literals"] = list(apps_in_literals)

        report["inputs"] = {appid: input_fields} if input_fields else {}

    # outputs
    outputs = defaultdict(list)
    output_blocks = task.get("outputs", [])
    for oblock in output_blocks:
        match oblock:

            # updating current record?
            case {"type": "setFieldValue", "mappings": mappings}:
                for mapping in mappings:
                    if value := mapping.get("value"):
                        outputs[appid].append(value)

            # another app's record?
            case {"applicationId": out_appid, "mappings": mappings}:
                for mapping in mappings:
                    if value := mapping.get("value"):
                        outputs[out_appid].append(value)

                # creating a record with back-reference?
                if brfi := oblock.get("backReferenceFieldId"):
                    outputs[appid].append(brfi)

    report["outputs"] = dict(outputs)

    # triggers
    report["triggers"] = task.get("triggers", [])

    # script analysis
    action = task.get("action", {})
    script = action.get("script", "")

    ## import statements
    import_refs = []
    if script:
        # Find all 'import module' statements
        import_refs += re.findall(
            r"^\s*import\s+([a-zA-Z0-9_\.]+)", script, re.MULTILINE
        )
        # Find all 'from package import mod1, mod2' statements
        from_imports = re.findall(
            r"^\s*from\s+([a-zA-Z0-9_\.]+)\s+import\s+([a-zA-Z0-9_\. ,]+)",
            script,
            re.MULTILINE,
        )
        # Split multiple imports and format
        for pkg, mods in from_imports:
            for mod in [m.strip() for m in mods.split(",")]:
                import_refs.append(f"from {pkg} import {mod}")

        report["imports"] = import_refs

        # convenience flag for python driver usage
        report["python_driver"] = any("swimlane" in ref for ref in import_refs)

        # ApplicationId used (python driver self-reference)?
        report["uses_ApplicationId"] = bool(re.search(r"ApplicationId", script))

        # .save() or .patch() used?
        report["uses_save"] = bool(re.search(r"\.save\(", script))
        report["uses_patch"] = bool(re.search(r"\.patch\(", script))

        # are named applications present?
        apps_in_script = [
            app_name
            for app_name in apps.APP_NAMES
            if re.search(rf"\b{app_name}\b", script)
        ]
        report["apps_in_script"] = apps_in_script

    return report


###########################################################################
# TASK PROCESSING (STAGE 2) -- Given App ids & names, do Task basics
###########################################################################


async def process_tasks(session):
    """Process all tasks and return a list of reports."""

    global TASK_IDS, TASK_MAP, TASK_NAMES  # pylint: disable=W0602

    logger.info("Pulling task list (light)")

    taskl_list = await fetch(session, "/task/light")
    logger.info("Processing %d tasks", len(taskl_list))

    # used in searches
    TASK_IDS = {taskl["id"] for taskl in taskl_list}
    TASK_NAMES = {taskl["name"] for taskl in taskl_list}

    # process all tasks concurrently
    jobs = [handle_taskl(session, taskl) for taskl in taskl_list]
    task_data = await asyncio.gather(*jobs)

    TASK_MAP = {task["id"]: task for task in task_data}

    return task_data
