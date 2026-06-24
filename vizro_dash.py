from __future__ import annotations

import json
import os
import base64
from typing import Any

import pandas as pd
import requests
import vizro.actions as va
import vizro.models as vm
import plotly.graph_objects as go
from vizro import Vizro
from vizro.managers import data_manager
from vizro.models.types import capture
from kedro.io import DataCatalog

DEFAULT_SERVER = os.environ.get("KEDRO_SERVER_URL", "http://127.0.0.1:8000")

# Minimal placeholder dataset for captured graph functions.
data_manager["__empty__"] = pd.DataFrame({"_": []})


@capture("graph")
def blank_figure(data_frame=None) -> go.Figure:
    return go.Figure()


@capture("action")
def trigger_kedro_run(
    server_url: str,
    pipeline: str,
    env: str,
    params_json: str,
    tags_csv: str,
    node_names_csv: str,
    from_nodes_csv: str,
    to_nodes_csv: str,
    is_async: bool,
    only_missing: bool,
) -> dict[str, Any]:
    """POST /run on the Kedro trigger server; return outputs for the right panel."""
    base = (server_url or DEFAULT_SERVER).strip().rstrip("/")
    selected_pipeline = (pipeline or "__default__").strip() or "__default__"

    def _split_csv(s: str) -> list[str] | None:
        parts = [p.strip() for p in (s or "").split(",") if p.strip()]
        return parts or None

    try:
        runtime_params = json.loads(params_json) if (params_json or "").strip() else {}
        if not isinstance(runtime_params, dict):
            return {
                "run_result": "**Invalid parameters:** JSON must be an object at the top level.",
                "metrics_text": "",
                "confusion_matrix_figure": go.Figure(),
            }
    except json.JSONDecodeError as e:
        return {
            "run_result": f"**Invalid JSON in parameters:** `{e}`",
            "metrics_text": "",
            "confusion_matrix_figure": go.Figure(),
        }

    payload: dict[str, Any] = {
        "pipelines": [selected_pipeline],
        "is_async": bool(is_async),
        "env": (env or "").strip() or None,
        "tags": _split_csv(tags_csv),
        "node_names": _split_csv(node_names_csv),
        "from_nodes": _split_csv(from_nodes_csv),
        "to_nodes": _split_csv(to_nodes_csv),
        "only_missing_outputs": bool(only_missing),
        "params": runtime_params,
    }
    payload = {k: v for k, v in payload.items() if v is not None}

    try:
        r = requests.post(f"{base}/run", json=payload, timeout=600)
        r.raise_for_status()
        result = r.json()
    except requests.exceptions.ConnectionError:
        return {
            "run_result": f"**Cannot connect** to Kedro server at `{base}`.",
            "metrics_text": "",
            "confusion_matrix_figure": go.Figure(),
        }
    except requests.exceptions.Timeout:
        return {
            "run_result": "**Request timed out** (waited up to 600s).",
            "metrics_text": "",
            "confusion_matrix_figure": go.Figure(),
        }
    except requests.exceptions.HTTPError as e:
        body = e.response.text if e.response is not None else ""
        return {
            "run_result": f"**HTTP {e.response.status_code if e.response else '?'}:**\n\n```\n{body[:4000]}\n```",
            "metrics_text": "",
            "confusion_matrix_figure": go.Figure(),
        }

    status = result.get("status")
    if status == "success":
        rid = result.get("run_id", "—")
        ms = result.get("duration_ms", "—")
        run_lines = [
            "## Run finished",
            "",
            f"- **Status:** success",
            f"- **Run ID:** `{rid}`",
            f"- **Duration (ms):** {ms}",
        ]
        result_config = result.get("result_config")
        catalog = DataCatalog.from_config(result_config)
        metrics = catalog.load("metrics") if "metrics" in catalog else None
        # metrics = result.get("metrics")
        metrics_md = ""
        if isinstance(metrics, dict) and metrics:
            r2 = metrics.get("r2_score")
            mae = metrics.get("mae")
            me = metrics.get("max_error")
            metrics_md = "\n".join(
                [
                    "### Metrics",
                    "",
                    f"- **r2_score:** {r2}" if r2 is not None else "- **r2_score:** —",
                    f"- **mae:** {mae}" if mae is not None else "- **mae:** —",
                    f"- **max_error:** {me}" if me is not None else "- **max_error:** —",
                ]
            )

        fig = go.Figure()
        cm_b64 = catalog["dummy_confusion_matrix"].preview() if "dummy_confusion_matrix" in catalog else None
        if isinstance(cm_b64, str) and cm_b64.strip():
            try:
                # Validate base64 and render as image in Plotly.
                _ = base64.b64decode(cm_b64.encode("ascii"), validate=False)
                fig = go.Figure(go.Image(source=f"data:image/png;base64,{cm_b64}"))
                fig.update_layout(margin=dict(l=0, r=0, t=30, b=0), title="Confusion matrix")
            except Exception:
                fig = go.Figure()

        
        return {
            "run_result": "\n".join(run_lines),
            "metrics_text": metrics_md,
            "confusion_matrix_figure": fig,
        }

    err = (result.get("error") or {}).get("message", "Unknown error")
    snippet = str(err)[:8000]
    return {
        "run_result": "\n".join(
            [
                "## Run failed",
                "",
                f"- **Status:** `{status}`",
                "",
                "### Error",
                "",
                f"```\n{snippet}\n```",
            ]
        ),
        "metrics_text": "",
        "confusion_matrix_figure": go.Figure(),
    }


def _dashboard() -> vm.Dashboard:
    # Form controls are not in the default `Page`/`Container` component unions yet.
    vm.Container.add_type("components", vm.UserInput)
    vm.Container.add_type("components", vm.TextArea)
    vm.Container.add_type("components", vm.Switch)
    vm.Container.add_type("components", vm.Button)
    vm.Container.add_type("components", vm.Text)

    # 12-column grid: left = run options (7), right = outcome (5).
    _GRID_7_5: list[list[int]] = [[0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1]]

    return vm.Dashboard(
        title="Kedro Pipeline Runner",
        pages=[
            vm.Page(
                title="Trigger run",
                layout=vm.Grid(
                    grid=_GRID_7_5,
                    row_min_height="560px",
                    row_gap="12px",
                    col_gap="16px",
                ),
                components=[
                    vm.Container(
                        id="run_options_panel",
                        title="Run options",
                        layout=vm.Flex(),
                        variant="outlined",
                        components=[
                            vm.UserInput(
                                id="server_url",
                                title="Kedro server URL",
                                placeholder=DEFAULT_SERVER,
                            ),
                            vm.UserInput(
                                id="pipeline",
                                title="Pipeline name",
                                placeholder="__default__",
                            ),
                            vm.UserInput(
                                id="env",
                                title="Environment",
                                placeholder="base",
                            ),
                            vm.TextArea(
                                id="params_json",
                                title="Runtime parameters (JSON object)",
                                placeholder='{"example_key": "example_value"}',
                            ),
                            vm.UserInput(
                                id="tags_csv",
                                title="Tags (comma-separated)",
                                placeholder="",
                            ),
                            vm.UserInput(
                                id="node_names_csv",
                                title="Node names (comma-separated)",
                                placeholder="",
                            ),
                            vm.UserInput(
                                id="from_nodes_csv",
                                title="From nodes (comma-separated)",
                                placeholder="",
                            ),
                            vm.UserInput(
                                id="to_nodes_csv",
                                title="To nodes (comma-separated)",
                                placeholder="",
                            ),
                            vm.Switch(id="is_async", title="Async run", value=False),
                            vm.Switch(id="only_missing", title="Only missing outputs", value=False),
                            vm.Button(
                                text="Trigger run",
                                actions=[
                                    # 1) Immediate feedback when the button is pressed (spinner until step 3).
                                    va.show_notification(
                                        id="run_progress_toast",
                                        title="Triggered",
                                        text="**Run triggered** — waiting for the server response.",
                                        variant="progress",
                                    ),
                                    # 2) Execute the HTTP run and render markdown into the result panel.
                                    vm.Action(
                                        function=trigger_kedro_run(
                                            server_url="server_url",
                                            pipeline="pipeline",
                                            env="env",
                                            params_json="params_json",
                                            tags_csv="tags_csv",
                                            node_names_csv="node_names_csv",
                                            from_nodes_csv="from_nodes_csv",
                                            to_nodes_csv="to_nodes_csv",
                                            is_async="is_async",
                                            only_missing="only_missing",
                                        ),
                                        outputs={
                                            "run_result": "run_result",
                                            "metrics_text": "metrics_text",
                                            "confusion_matrix_figure": "confusion_matrix_graph.figure",
                                        },
                                    ),
                                    # 3) Same toast turns green once the request returns (HTTP layer succeeded).
                                    va.update_notification(
                                        notification="run_progress_toast",
                                        title="Response received",
                                        text="Check the **Run result** panel for the pipeline outcome.",
                                        variant="success",
                                    ),
                                ],
                            ),
                        ],
                        extra={
                            # Passed through to `dbc.Container`: scroll long forms on the left.
                            "style": {
                                "maxHeight": "calc(100vh - 10rem)",
                                "overflowY": "auto",
                                "paddingRight": "0.25rem",
                            },
                        },
                    ),
                    vm.Container(
                        id="run_outcome_panel",
                        title="Run result",
                        layout=vm.Flex(),
                        variant="outlined",
                        components=[
                            vm.Text(
                                id="run_result",
                                text="Fill the form on the left and click **Trigger run**.",
                            ),
                            vm.Text(
                                id="metrics_text",
                                text="",
                            ),
                            vm.Graph(
                                id="confusion_matrix_graph",
                                figure=blank_figure("__empty__"),
                            ),
                        ],
                    ),
                ],
            )
        ],
    )


if __name__ == "__main__":
    dashboard = _dashboard()
    app = Vizro().build(dashboard)
    app.run(debug=True, port=8050)
