import streamlit as st
import requests

st.set_page_config(page_title="Kedro Runner", layout="centered")
st.title("Kedro Pipeline Runner")

KEDRO_SERVER_URL = "http://127.0.0.1:8000"

pipeline = st.text_input("Pipeline name", "__default__")

if st.button("▶️ Run Pipeline"):
    with st.spinner("Running pipeline..."):
        try:
            payload = {"pipeline_names": [pipeline] if pipeline != "__default__" else None}
            payload = {k: v for k, v in payload.items() if v is not None}

            response = requests.post(f"{KEDRO_SERVER_URL}/run", json=payload, timeout=600)
            response.raise_for_status()
            result = response.json()

            if result.get("status") == "success":
                st.success(f"✅ Run succeeded!  Run ID: `{result['run_id']}`  •  Duration: {result['duration_ms']:.0f} ms")
            else:
                st.error(f"❌ Run failed: {result.get('error', {}).get('message', 'Unknown error')}")

        except requests.exceptions.ConnectionError:
            st.error(f"Cannot connect to Kedro server at {KEDRO_SERVER_URL}. Is it running?")
        except requests.exceptions.Timeout:
            st.error("Request timed out.")
        except requests.exceptions.HTTPError as e:
            st.error(f"HTTP {e.response.status_code}: {e.response.text}")
        except Exception as e:
            st.error(f"Unexpected error: {e}")
