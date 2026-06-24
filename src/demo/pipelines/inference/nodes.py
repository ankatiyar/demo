import logging
from typing import Any

import pandas as pd
from sklearn.linear_model import LinearRegression


def select_inference_features(data: dict[str, Any], features: list[str]) -> pd.DataFrame:
	"""Builds a single-row feature table from one JSON input record.

	Args:
		data: JSON-like dictionary containing one inference record.
		features: Feature column names expected by the model.

	Returns:
		Single-row dataframe containing only model features.

	Raises:
		ValueError: If required features are missing in the input JSON.
	"""
	missing_features = [feature for feature in features if feature not in data]
	if missing_features:
		raise ValueError(f"Missing features in inference input: {missing_features}")

	feature_row = {feature: data[feature] for feature in features}
	return pd.DataFrame([feature_row])


def predict_price(regressor: LinearRegression, X_inference: pd.DataFrame) -> dict[str, float]:
	"""Runs inference and returns one predicted price as a dictionary.

	Args:
		regressor: Trained model.
		X_inference: Single-row inference dataframe with model features.

	Returns:
		Dictionary containing the predicted price.
	"""
	logger = logging.getLogger(__name__)
	prediction = float(regressor.predict(X_inference)[0])
	logger.info("Generated prediction for one input record.")
	return {"predicted_price": prediction}
