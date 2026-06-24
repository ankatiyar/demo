"""
This is a boilerplate pipeline 'inference'
generated using Kedro 1.3.1
"""

from kedro.pipeline import Node, Pipeline

from .nodes import predict_price, select_inference_features


def create_pipeline(**kwargs) -> Pipeline:
    return Pipeline(
        [
            Node(
                func=select_inference_features,
                inputs=["params:inference_input", "params:inference_features"],
                outputs="X_inference",
                name="select_inference_features_node",
            ),
            Node(
                func=predict_price,
                inputs=["regressor", "X_inference"],
                outputs="inference_prediction",
                name="predict_price_node",
            ),
        ]
    )
