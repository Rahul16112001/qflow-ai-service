"""
app/core/learning/training_dataset_builder.py

Phase 17 — TrainingDatasetBuilder

Offline job that converts stored interaction events
into structured training datasets.
NOT called during live requests — run manually or via cron.

Output format: JSONL — one JSON object per line.
Timestamp in filename — no overwrites.

🔒 RULES:
- Never raises — all methods try/except
- Creates output_path directory if not exists
- Singleton: dataset_builder
"""

import json
import logging
import os
import time

logger = logging.getLogger("training_dataset_builder")


class TrainingDatasetBuilder:
    """
    Converts LearningRepository data into JSONL training datasets.
    Singleton created in bootstrap.
    """

    def __init__(
        self,
        learning_repository=None,
        output_path: str = "datasets/",
    ) -> None:
        self._learning_repository = learning_repository
        self._output_path = output_path if isinstance(output_path, str) else "datasets/"

    def build_tool_selection_dataset(self, limit: int = 1000) -> str:
        """
        Build dataset for fine-tuning tool selection.
        Returns output file path. Never raises.
        """
        try:
            limit = limit if isinstance(limit, int) and limit > 0 else 1000
            if self._learning_repository is None:
                logger.warning("dataset_builder: no repository — skipping")
                return ""

            interactions = self._learning_repository.get_interactions(
                success=True, limit=limit
            )

            records = []
            for interaction in interactions:
                tools_called = interaction.get("tools_called") or []
                if not isinstance(tools_called, list) or not tools_called:
                    continue
                prompt = interaction.get("message")
                prompt = prompt if isinstance(prompt, str) else ""
                completion = tools_called[0]
                completion = completion if isinstance(completion, str) else ""

                records.append({
                    "prompt":     prompt,
                    "completion": completion,
                    "model":      interaction.get("model_used", ""),
                })

            if not records:
                logger.warning("dataset_builder: no tool selection records found")
                return ""

            os.makedirs(self._output_path, exist_ok=True)
            timestamp = int(time.time())
            filepath = os.path.join(
                self._output_path,
                f"tool_selection_{timestamp}.jsonl"
            )

            with open(filepath, "w", encoding="utf-8") as f:
                for record in records:
                    f.write(json.dumps(record, ensure_ascii=False) + "\n")

            logger.info(
                "dataset_builder: wrote %d tool selection records to %s",
                len(records), filepath,
            )
            return filepath

        except Exception as e:
            logger.warning(
                "dataset_builder: build_tool_selection_dataset failed: %s", str(e)
            )
            return ""

    def build_failure_dataset(self, limit: int = 500) -> str:
        """
        Build dataset of failure cases for analysis.
        Returns output file path. Never raises.
        """
        try:
            limit = limit if isinstance(limit, int) and limit > 0 else 500
            if self._learning_repository is None:
                logger.warning("dataset_builder: no repository — skipping")
                return ""

            interactions = self._learning_repository.get_interactions(
                success=False, limit=limit
            )

            records = []
            for interaction in interactions:
                prompt = interaction.get("message")
                prompt = prompt if isinstance(prompt, str) else ""
                response = interaction.get("response")
                response = response if isinstance(response, str) else ""

                records.append({
                    "prompt":           prompt,
                    "model":            interaction.get("model_used", ""),
                    "tools_attempted":  interaction.get("tools_called") or [],
                    "response":         response,
                })

            if not records:
                logger.warning("dataset_builder: no failure records found")
                return ""

            os.makedirs(self._output_path, exist_ok=True)
            timestamp = int(time.time())
            filepath = os.path.join(
                self._output_path,
                f"failures_{timestamp}.jsonl"
            )

            with open(filepath, "w", encoding="utf-8") as f:
                for record in records:
                    f.write(json.dumps(record, ensure_ascii=False) + "\n")

            logger.info(
                "dataset_builder: wrote %d failure records to %s",
                len(records), filepath,
            )
            return filepath

        except Exception as e:
            logger.warning(
                "dataset_builder: build_failure_dataset failed: %s", str(e)
            )
            return ""

    def build_summary(self) -> dict:
        """
        Return stats from learning_repository.
        Prints human-readable summary. Never raises.
        """
        try:
            if self._learning_repository is None:
                empty = {
                    "total_interactions": 0,
                    "success_rate":       0.0,
                    "model_usage":        {},
                    "tool_usage":         {},
                    "outcome_counts":     {},
                }
                print("=== Learning Summary ===")
                print("No repository available.")
                return empty

            stats = self._learning_repository.get_stats()

            print("=== Learning Summary ===")
            print(f"Total interactions : {stats.get('total_interactions', 0)}")
            print(f"Success rate       : {stats.get('success_rate', 0.0)}")
            print(f"Model usage        : {stats.get('model_usage', {})}")
            print(f"Tool usage         : {stats.get('tool_usage', {})}")
            print(f"Outcome counts     : {stats.get('outcome_counts', {})}")
            print("========================")

            return stats

        except Exception as e:
            logger.warning("dataset_builder: build_summary failed: %s", str(e))
            return {
                "total_interactions": 0,
                "success_rate":       0.0,
                "model_usage":        {},
                "tool_usage":         {},
                "outcome_counts":     {},
            }


dataset_builder = TrainingDatasetBuilder()