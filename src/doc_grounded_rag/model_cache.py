"""Find pinned models in the local Hugging Face cache."""

from huggingface_hub import snapshot_download


def cached_model_path(model_name: str, revision: str) -> str:
    """Return the cached folder of a pinned model without using the network.

    Load models from this path, not by name. Given a name, transformers asks the
    Hub about the model on every load, even with local_files_only.
    """
    return snapshot_download(model_name, revision=revision, local_files_only=True)
