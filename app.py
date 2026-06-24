import streamlit as st
import requests
import json
from kedro.io import DataCatalog
from PIL import Image
import io
import base64

st.set_page_config(page_title="Kedro Run Trigger", layout="wide")

st.title("🚀 Kedro Pipeline Runner")

# Kedro server configuration
KEDRO_SERVER_URL = "http://127.0.0.1:8000"

def _post_run(payload: dict) -> dict:
    response = requests.post(
        f"{KEDRO_SERVER_URL}/run",
        json=payload,
        timeout=600,
    )
    response.raise_for_status()
    return response.json()


def _split_csv_values(value: str) -> list[str] | None:
    items = [item.strip() for item in (value or "").split(",") if item.strip()]
    return items or None


tab_run, tab_predict = st.tabs(["Run Pipeline", "Make Prediction"])

with tab_run:
    st.sidebar.header("Parameters")
    with st.sidebar.form("run_form"):
        selected_pipeline = st.text_input("Pipeline Name", "__default__", help="Name of the pipeline to run")
        _run_name = st.text_input("Run Name (optional)", "")

        is_async = st.checkbox("Async Run", False)
        _runner = st.selectbox("Runner", ["sequential_runner", "parallel_runner"], help="Sequential or parallel execution")

        env = st.text_input("Environment", "base", help="Environment for parameter overrides")

        params_input = st.text_area(
            "Parameters (JSON format)",
            value='{"example_key": "example_value"}',
            height=100,
            help="Provide runtime parameters as JSON (e.g., {\"learning_rate\": 0.01, \"epochs\": 100})",
        )

        tags_input = st.text_input("Tags (comma-separated)", "", help="Run only nodes with these tags")
        node_names_input = st.text_input("Node Names (comma-separated)", "", help="Specific node names to run")

        only_missing = st.checkbox("Only Missing Outputs", False, help="Run only nodes with missing outputs")
        from_nodes_input = st.text_input("From Nodes (comma-separated)", "", help="Start execution from these nodes")
        to_nodes_input = st.text_input("To Nodes (comma-separated)", "", help="Stop execution at these nodes")

        submit_button = st.form_submit_button("▶️ Trigger Run")

    col1, col2 = st.columns([2, 1])
    with col1:
        st.subheader("Run Result")
        output_placeholder = st.empty()

    with col2:
        st.subheader("Run Status")
        status_placeholder = st.empty()

    if submit_button:
        status_placeholder.info("⏳ Running...")

        try:
            tags = [t.strip() for t in tags_input.split(",") if t.strip()] if tags_input else None
            node_names = [n.strip() for n in node_names_input.split(",") if n.strip()] if node_names_input else None
            from_nodes = [n.strip() for n in from_nodes_input.split(",") if n.strip()] if from_nodes_input else None
            to_nodes = [n.strip() for n in to_nodes_input.split(",") if n.strip()] if to_nodes_input else None

            try:
                runtime_params = json.loads(params_input) if params_input.strip() else {}
            except json.JSONDecodeError as e:
                status_placeholder.error(f"❌ Invalid JSON in parameters: {str(e)}")
                st.stop()

            payload = {
                "pipeline_names": _split_csv_values(selected_pipeline),
                "is_async": is_async,
                "tags": tags,
                "node_names": node_names,
                "from_nodes": from_nodes,
                "to_nodes": to_nodes,
                "only_missing_outputs": only_missing,
                "params": runtime_params,
            }
            payload = {k: v for k, v in payload.items() if v is not None}

            result = _post_run(payload)

            if result.get("status") == "success":
                status_placeholder.success(f"✅ Run completed successfully! (ID: {result.get('run_id')})")

                st.divider()
                m1, m2 = st.columns(2)
                with m1:
                    st.metric("Run ID", result.get("run_id"))
                with m2:
                    st.metric("Duration (ms)", result.get("duration_ms"))

                result_config = result.get("result_config")
                if result_config:
                    try:
                        catalog = DataCatalog.from_config(result_config)

                        st.subheader("Results")
                        r1, r2 = st.columns(2)

                        with r1:
                            try:
                                confusion_matrix_preview = catalog["dummy_confusion_matrix"].preview()
                                st.write("**Confusion Matrix**")
                                base64_string = str(confusion_matrix_preview)
                                image_data = base64.b64decode(base64_string)
                                image = Image.open(io.BytesIO(image_data))
                                st.image(image, width=400)
                            except Exception as e:
                                st.warning(f"Could not load confusion matrix: {str(e)}")

                        with r2:
                            try:
                                shuttle_plot = catalog.load("shuttle_passenger_capacity_plot_exp")
                                st.write("**Shuttle Passenger Capacity**")
                                st.plotly_chart(shuttle_plot, use_container_width=False, width=400, height=400)
                            except Exception as e:
                                st.warning(f"Could not load shuttle plot: {str(e)}")

                        try:
                            metrics = catalog.load("metrics")
                            st.subheader("Metrics")
                            if isinstance(metrics, dict):
                                st.json(metrics)
                            else:
                                st.write(metrics)
                        except Exception:
                            st.info("No metrics dataset found in the result catalog.")
                    except Exception as e:
                        st.error(f"Error loading catalog: {str(e)}")
                        st.subheader("Result Configuration")
                        st.json(result_config)

            else:
                status_placeholder.error(f"❌ Run failed with status: {result.get('status')}")
                if result.get("error"):
                    st.error(f"Error: {result['error'].get('message', 'Unknown error')}")
                st.subheader("Full Response")
                output_placeholder.json(result)

        except requests.exceptions.ConnectionError:
            status_placeholder.error(f"❌ Cannot connect to Kedro server at {KEDRO_SERVER_URL}")
            st.error("Make sure the Kedro server is running at http://127.0.0.1:8000")
        except requests.exceptions.Timeout:
            status_placeholder.error("❌ Request timed out")
        except requests.exceptions.HTTPError as e:
            status_placeholder.error(f"❌ HTTP Error: {e.response.status_code}")
            st.error(f"Response: {e.response.text}")
        except Exception as e:
            status_placeholder.error(f"❌ Error: {str(e)}")

with tab_predict:
    st.subheader("🔮 Single Input Price Prediction")
    st.caption("Enter one record. The app sends these values to the Kedro HTTP server as runtime params.")

    with st.form("prediction_form"):
        p1, p2, p3 = st.columns(3)
        with p1:
            engines = st.number_input("🛠️ Engines", min_value=1, value=4, step=1)
            crew = st.number_input("👨‍✈️ Crew", min_value=1, value=6, step=1)
            company_rating = st.number_input("⭐ Company Rating", min_value=0.0, max_value=1.0, value=0.85, step=0.01)
        with p2:
            passenger_capacity = st.number_input("🪑 Passenger Capacity", min_value=1, value=180, step=1)
            review_scores_rating = st.number_input("📝 Review Scores Rating", min_value=0.0, max_value=100.0, value=87.0, step=0.1)
        with p3:
            d_check_complete = st.checkbox("✅ D Check Complete", value=True)
            moon_clearance_complete = st.checkbox("🌕 Moon Clearance Complete", value=True)
            iata_approved = st.checkbox("🛂 IATA Approved", value=True)

        predict_submit = st.form_submit_button("🔮 Predict Price")

    if predict_submit:
        inference_input = {
            "engines": int(engines),
            "passenger_capacity": int(passenger_capacity),
            "crew": int(crew),
            "d_check_complete": bool(d_check_complete),
            "moon_clearance_complete": bool(moon_clearance_complete),
            "iata_approved": bool(iata_approved),
            "company_rating": float(company_rating),
            "review_scores_rating": float(review_scores_rating),
        }

        runtime_params = {"inference_input": inference_input}
        payload = {
            "pipeline_names": ["inference"],
            "is_async": False,
            "params": runtime_params,
        }


        try:
            result = _post_run(payload)
            if result.get("status") != "success":
                st.error(f"Prediction run failed: {result.get('status')}")
                st.json(result)
            else:
                result_config = result.get("result_config")
                if not result_config:
                    st.error("Prediction run succeeded but no result_config was returned.")
                else:
                    catalog = DataCatalog.from_config(result_config)
                    prediction = catalog.load("inference_prediction")
                    predicted_price = prediction.get("predicted_price") if isinstance(prediction, dict) else None
                    if predicted_price is None:
                        st.error("Prediction completed but no 'predicted_price' was found in output.")
                    else:
                        st.success("✅ Prediction completed")
                        st.metric("💵 Predicted Price", f"${float(predicted_price):,.2f}")
        except requests.exceptions.ConnectionError:
            st.error(f"Cannot connect to Kedro server at {KEDRO_SERVER_URL}")
        except requests.exceptions.Timeout:
            st.error("Prediction request timed out")
        except requests.exceptions.HTTPError as e:
            st.error(f"HTTP Error: {e.response.status_code}")
            st.code(e.response.text)
        except Exception as e:
            st.error(f"Unexpected error: {str(e)}")