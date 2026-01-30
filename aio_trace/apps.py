"""App-related analysis functions."""

# IGNORE: pylint use of global
# pylint: disable=W0603

import asyncio
from aio_trace.core import fetch
from aio_trace import tasks
from . import package_logger as logger

###########################################################################
# GLOBALS
###########################################################################

APP_MAP = {}
APP_NAMES = set()
APP_IDS = set()

##########################################################################
# WORKFLOW PROCESSING FOR CONDITIONAL PATHS ENDING IN INTEGRATIONS
##########################################################################


def find_integration_paths(stage, conditions_so_far):
    """Recursively find all integration action paths in a workflow."""
    paths = []
    # Add this stage's conditions to the path
    new_conditions = conditions_so_far + stage.get("conditions", [])
    # Check actions for integrations
    for action in stage.get("actions", []):
        if action.get("actionType") == "integration":
            paths.append({"conditions": new_conditions, "action": action})
    # Recurse into child stages
    for child in stage.get("stages", []):
        paths.extend(find_integration_paths(child, new_conditions))
    return paths


async def process_workflow(session, workflow_id):
    """Fetch and analyze a workflow to find integration paths."""
    logger.info("Processing workflow id=%s", workflow_id)

    workflow = await fetch(session, f"workflow/{workflow_id}")
    stages = workflow.get("stages", [])

    # collect all workflow paths leading to integration actions
    all_paths = []
    for stage in stages:
        all_paths.extend(find_integration_paths(stage, []))

    # add found paths to relevant integration
    for path in all_paths:

        task_id = path["action"].get("taskId", None)

        if task_id in tasks.TASK_MAP:
            integration = tasks.TASK_MAP[task_id]
            if "workflow_paths" not in integration:
                integration["workflow_paths"] = []
            path_description = {
                "app_id": workflow_id,
                "app_name": APP_MAP.get(workflow_id, {}).get("name"),
                "path": path,
            }
            integration["workflow_paths"].append(path_description)
        else:
            logger.warning(
                "Workflow action for unknown task id=%s, app id=%s, app_name=%s",
                task_id,
                workflow_id,
                APP_MAP[workflow_id].get("name", None),
            )


###########################################################################
# BUTTON AND WIDGET EXTRACTION FROM LAYOUT
###########################################################################


def refs_in_script(widget_obj):
    """Extract app names, ids, task names, ids mentioned in a script."""
    found_app_names = set()
    found_app_ids = set()
    found_task_names = set()
    found_task_ids = set()

    name = widget_obj.get("name", "Unnamed Widget")
    code = widget_obj.get("code", "")

    for app_name in APP_NAMES:
        if app_name in code:
            found_app_names.add(app_name)

    for app_id in APP_IDS:
        if app_id in code:
            found_app_ids.add(app_id)

    for task_name in tasks.TASK_NAMES:
        if task_name in code:
            found_task_names.add(task_name)

    for task_id in tasks.TASK_IDS:
        if task_id in code:
            found_task_ids.add(task_id)

    if found_task_names or found_task_ids or found_app_names or found_app_ids:
        return {
            "name": name,
            "app_names": list(found_app_names),
            "app_ids": list(found_app_ids),
            "task_names": list(found_task_names),
            "task_ids": list(found_task_ids),
        }
    return None


def buttons_widgets(obj_list):
    """Recursively extract buttons & widgets from layout tree."""
    found_buttons = []
    found_widgets = []

    for obj in obj_list:
        match obj:

            case {"children": children}:
                child_buttons, child_widgets = buttons_widgets(children)
                found_buttons.extend(child_buttons)
                found_widgets.extend(child_widgets)

            case {"layoutType": "integration", "name": button_name, "taskId": taskid}:
                # logger.info(f"Found button: {button_name}")
                found_buttons.append({"taskid": taskid, "name": button_name})

            case {"layoutType": "widget", "name": name, "code": code}:
                # logger.info(f"Found widget: {name}")
                found_widgets.append({"name": name, "code": code})

    return found_buttons, found_widgets


def process_found_buttons(app, found_buttons):
    """Add found button info to relevant integration."""
    for button in found_buttons:
        taskid = button["taskid"]
        if taskid in tasks.TASK_MAP:
            integration = tasks.TASK_MAP[taskid]
            if "buttons" not in integration:
                integration["buttons"] = []
            integration["buttons"].append(
                {
                    "app_id": app["id"],
                    "app_name": app["name"],
                    "button_name": button["name"],
                }
            )
        else:
            logger.warning("Button '%s' for unknown task id=%s", button["name"], taskid)


def process_found_widgets(app, found_widgets):
    """Add found widget info to relevant integration."""

    # look for app/task refs in widgets. (List may contain None entries)
    found_refs = map(refs_in_script, found_widgets)
    with_refs = [fa for fa in found_refs if fa is not None]

    for ref in with_refs:
        if taskids := ref.get("task_ids", []):
            for taskid in taskids:
                if taskid in tasks.TASK_MAP:
                    integration = tasks.TASK_MAP[taskid]
                    if "widgets" not in integration:
                        integration["widgets"] = []
                    integration["widgets"].append(
                        {
                            "app_id": app["id"],
                            "app_name": app["name"],
                            "widget_name": ref["name"],
                        }
                    )
                else:
                    logger.warning(
                        "Widget '%s' for unknown task id=%s", ref["name"], taskid
                    )

        if tasknames := ref.get("task_names", []):
            for taskname in tasknames:
                for taskid, task in tasks.TASK_MAP.items():
                    if task.get("name") == taskname:
                        if "widgets" not in task:
                            task["widgets"] = []
                        task["widgets"].append(
                            {
                                "app_id": app["id"],
                                "app_name": app["name"],
                                "widget_name": ref["name"],
                            }
                        )
                        break

    if len(with_refs) > 0:
        logger.debug(
            "App id=%s name=%s has %d widgets with app/task refs: %s",
            app["id"],
            app["name"],
            len(with_refs),
            with_refs,
        )


async def buttons_widgets_from_layout(app):
    """Extract integration buttons from app layout tree."""
    found_buttons, found_widgets = buttons_widgets(app.get("layout", []))

    process_found_buttons(app, found_buttons)
    process_found_widgets(app, found_widgets)


async def process_app(session, appid):
    """Fetch app details and populate APP_MAP."""
    global APP_MAP  # pylint: disable=W0602

    logger.info(
        "Processing app id=%s, name=%s", appid, APP_MAP.get(appid, {}).get("name")
    )

    # fetch detailed app object
    app = await fetch(session, f"app/{appid}")

    # accumulate the global app_map, including field details
    APP_MAP[app["id"]]["fields"] = {
        field["id"]: {
            "id": field["id"],
            "key": field["key"],
            "name": field["name"],
            "values": {v["id"]: v["name"] for v in field.get("values", [])},
        }
        for field in app.get("fields", [])
    }

    # We have all the app information (incl. field definitions)
    # We also have task information (incl. names & ids, in Task globals)
    # That's enough to process workflow and layout (widgets & buttons)

    await asyncio.gather(
        *[process_workflow(session, app["id"]), buttons_widgets_from_layout(app)]
    )


###########################################################################
# APP PROCESSING (STAGE 3) -- Processing Apps adds to the Task reports
###########################################################################


async def process_apps(session):
    """Process all apps in APP_IDS."""
    await asyncio.gather(*[process_app(session, appid) for appid in APP_IDS])


###########################################################################
# APP INITIALIZATION (STAGE 1) - Data needed for Task Analysis
###########################################################################


async def app_initialize(session):
    """Fetch all apps (light version) to get names & ids."""
    global APP_NAMES, APP_IDS, APP_MAP  # pylint: disable=W0602

    logger.info("Pulling all apps (light), populating APP_NAMES and APP_IDS")
    apps_light = await fetch(session, "app/light")
    logger.info("Found %d apps", len(apps_light))

    APP_MAP = {app["id"]: {"name": app["name"], "fields": {}} for app in apps_light}
    APP_NAMES = {app["name"] for app in apps_light}
    APP_IDS = {app["id"] for app in apps_light}
