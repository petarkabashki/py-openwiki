from typing import Any, Optional
from deepagents.backends import LocalShellBackend
from deepagents.backends.protocol import WriteResult, EditResult
from openwiki_py.constants import OPEN_WIKI_DIR

MUTATION_PATH_METADATA_KEY = "openwikiMutationPath"

class OpenWikiLocalShellBackend(LocalShellBackend):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        docs_only = kwargs.pop("docsOnly", kwargs.pop("docs_only", False))
        output_mode = kwargs.pop("outputMode", kwargs.pop("output_mode", "repository"))
        
        # Map camelCase to snake_case for deepagents LocalShellBackend
        if "rootDir" in kwargs:
            kwargs["root_dir"] = kwargs.pop("rootDir")
        if "virtualMode" in kwargs:
            kwargs["virtual_mode"] = kwargs.pop("virtualMode")
            
        super().__init__(*args, **kwargs)
        self.docs_only = docs_only
        self.output_mode = output_mode

    def write(self, file_path: str, content: str) -> WriteResult:
        error = self.get_docs_only_write_error(file_path)
        if error:
            return WriteResult(error=error)
        return mark_mutation(super().write(file_path, content), file_path)

    def edit(
        self,
        file_path: str,
        old_string: str,
        new_string: str,
        replace_all: bool = False,
    ) -> EditResult:
        error = self.get_docs_only_write_error(file_path)
        if error:
            return EditResult(error=error)
        return mark_mutation(
            super().edit(file_path, old_string, new_string, replace_all),
            file_path,
        )

    def get_docs_only_write_error(self, file_path: str) -> Optional[str]:
        if (
            not self.docs_only
            or self.output_mode == "local-wiki"
            or is_openwiki_docs_path(file_path)
        ):
            return None

        return f"OpenWiki repository init/update runs may only write under /{OPEN_WIKI_DIR}/. Refused path: {file_path}"

def mark_mutation(result: Any, file_path: str) -> Any:
    if hasattr(result, "error") and not result.error:
        if not hasattr(result, "metadata") or result.metadata is None:
            result.metadata = {}
        result.metadata[MUTATION_PATH_METADATA_KEY] = getattr(result, "path", None) or file_path
    return result

def is_openwiki_docs_path(file_path: str) -> bool:
    normalized = file_path.strip().replace("\\", "/")
    virtual_path = normalized.lstrip("/")
    return (
        virtual_path == OPEN_WIKI_DIR or virtual_path.startswith(f"{OPEN_WIKI_DIR}/")
    )
