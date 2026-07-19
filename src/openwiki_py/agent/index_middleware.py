import re
import yaml
import asyncio
import posixpath
import urllib.parse
from typing import Any, Dict, List, Optional, Callable, Awaitable
from langchain.agents.middleware.types import AgentMiddleware
from openwiki_py.agent.types import OpenWikiOutputMode
from openwiki_py.agent.frontmatter import (
    UniqueKeyLoader,
    add_frontmatter_warning,
    add_frontmatter_warning_sync,
)

INDEX_FILE = "index.md"
LOG_FILE = "log.md"
EXCLUDED_FILES = {
    INDEX_FILE,
    LOG_FILE,
    "_plan.md",
    "INSTRUCTIONS.md",
}

class OpenWikiIndexMiddleware(AgentMiddleware[Any, Any, Any]):
    def __init__(self, backend: Any, output_mode: OpenWikiOutputMode):
        super().__init__()
        self.backend = backend
        self.output_mode = output_mode

    def wrap_tool_call(
        self,
        request: Any,
        handler: Callable[[Any], Any],
    ) -> Any:
        result = handler(request)
        return add_frontmatter_warning_sync(
            result,
            self.backend,
            self.output_mode,
            request.tool_call["name"],
        )

    async def awrap_tool_call(
        self,
        request: Any,
        handler: Callable[[Any], Awaitable[Any]],
    ) -> Any:
        result = await handler(request)
        return await add_frontmatter_warning(
            result,
            self.backend,
            self.output_mode,
            request.tool_call["name"],
        )

    def after_agent(self, state: Any, runtime: Any) -> Optional[Dict[str, Any]]:
        synchronize_wiki_indexes_sync(self.backend, self.output_mode)
        return None

    async def aafter_agent(self, state: Any, runtime: Any) -> Optional[Dict[str, Any]]:
        await synchronize_wiki_indexes(self.backend, self.output_mode)
        return None

def create_openwiki_index_middleware(
    backend: Any,
    output_mode: OpenWikiOutputMode,
) -> OpenWikiIndexMiddleware:
    return OpenWikiIndexMiddleware(backend, output_mode)

async def synchronize_wiki_indexes(
    backend: Any,
    output_mode: OpenWikiOutputMode,
) -> None:
    root = "/" if output_mode == "local-wiki" else "/openwiki"
    for directory in await collect_directories(backend, root, True):
        await synchronize_directory(backend, directory, root)

def synchronize_wiki_indexes_sync(
    backend: Any,
    output_mode: OpenWikiOutputMode,
) -> None:
    root = "/" if output_mode == "local-wiki" else "/openwiki"
    for directory in collect_directories_sync(backend, root, True):
        synchronize_directory_sync(backend, directory, root)

async def collect_directories(
    backend: Any,
    directory_path: str,
    allow_missing: bool = False,
) -> List[Dict[str, Any]]:
    if hasattr(backend, "als"):
        result = await backend.als(directory_path)
    elif hasattr(backend, "ls"):
        result = backend.ls(directory_path)
    else:
        # Check if backend has custom mock ls/als
        result = backend.ls(directory_path)
        if asyncio.iscoroutine(result):
            result = await result

    error = getattr(result, "error", None) or (result.get("error") if isinstance(result, dict) else None)
    if error:
        if allow_missing:
            return []
        raise RuntimeError(f"Unable to list {directory_path}: {error}")

    entries = getattr(result, "entries", None) or getattr(result, "files", None) or (
        result.get("entries") or result.get("files") if isinstance(result, dict) else None
    ) or []

    children = [
        entry for entry in entries
        if entry.get("is_dir") and not entry_name(entry).startswith(".")
    ]

    descendants = []
    for entry in children:
        child_path = posix_join(directory_path, entry_name(entry))
        sub_dirs = await collect_directories(backend, child_path)
        descendants.extend(sub_dirs)

    return descendants + [{"entries": entries, "path": directory_path}]

def collect_directories_sync(
    backend: Any,
    directory_path: str,
    allow_missing: bool = False,
) -> List[Dict[str, Any]]:
    result = backend.ls(directory_path)

    error = getattr(result, "error", None) or (result.get("error") if isinstance(result, dict) else None)
    if error:
        if allow_missing:
            return []
        raise RuntimeError(f"Unable to list {directory_path}: {error}")

    entries = getattr(result, "entries", None) or getattr(result, "files", None) or (
        result.get("entries") or result.get("files") if isinstance(result, dict) else None
    ) or []

    children = [
        entry for entry in entries
        if entry.get("is_dir") and not entry_name(entry).startswith(".")
    ]

    descendants = []
    for entry in children:
        child_path = posix_join(directory_path, entry_name(entry))
        sub_dirs = collect_directories_sync(backend, child_path)
        descendants.extend(sub_dirs)

    return descendants + [{"entries": entries, "path": directory_path}]

async def synchronize_directory(
    backend: Any,
    directory: Dict[str, Any],
    root: str,
) -> None:
    files = []
    directories = []
    entries = directory.get("entries", [])
    dir_path = directory.get("path", "")

    for entry in entries:
        name = entry_name(entry)
        if not name or name.startswith("."):
            continue

        if entry.get("is_dir"):
            directories.append({"href": f"{urllib.parse.quote(name)}/", "label": name})
            continue

        if not name.lower().endswith(".md") or name in EXCLUDED_FILES:
            continue

        file_path = posix_join(dir_path, name)
        content = await read_text(backend, file_path)
        metadata = parse_frontmatter(content, file_path)
        files.append({
            "description": metadata.get("description"),
            "href": urllib.parse.quote(name),
            "label": metadata.get("title") or posixpath.splitext(name)[0]
        })

    index_path = posix_join(dir_path, INDEX_FILE)
    content = render_index(files, directories, dir_path == root)

    existing = None
    if any(not entry.get("is_dir") and entry_name(entry) == INDEX_FILE for entry in entries):
        existing = await read_text_safe(backend, index_path)

    if existing == content:
        return

    if existing is not None:
        if hasattr(backend, "aedit"):
            result = await backend.aedit(index_path, existing, content)
        else:
            result = backend.edit(index_path, existing, content)
            if asyncio.iscoroutine(result):
                result = await result
    else:
        if hasattr(backend, "awrite"):
            result = await backend.awrite(index_path, content)
        else:
            result = backend.write(index_path, content)
            if asyncio.iscoroutine(result):
                result = await result

    if result.error:
        raise RuntimeError(f"Unable to write {index_path}: {result.error}")

def synchronize_directory_sync(
    backend: Any,
    directory: Dict[str, Any],
    root: str,
) -> None:
    files = []
    directories = []
    entries = directory.get("entries", [])
    dir_path = directory.get("path", "")

    for entry in entries:
        name = entry_name(entry)
        if not name or name.startswith("."):
            continue

        if entry.get("is_dir"):
            directories.append({"href": f"{urllib.parse.quote(name)}/", "label": name})
            continue

        if not name.lower().endswith(".md") or name in EXCLUDED_FILES:
            continue

        file_path = posix_join(dir_path, name)
        content = read_text_sync(backend, file_path)
        metadata = parse_frontmatter(content, file_path)
        files.append({
            "description": metadata.get("description"),
            "href": urllib.parse.quote(name),
            "label": metadata.get("title") or posixpath.splitext(name)[0]
        })

    index_path = posix_join(dir_path, INDEX_FILE)
    content = render_index(files, directories, dir_path == root)

    existing = None
    if any(not entry.get("is_dir") and entry_name(entry) == INDEX_FILE for entry in entries):
        existing = read_text_safe_sync(backend, index_path)

    if existing == content:
        return

    if existing is not None:
        result = backend.edit(index_path, existing, content)
    else:
        result = backend.write(index_path, content)

    if result.error:
        raise RuntimeError(f"Unable to write {index_path}: {result.error}")

def render_index(
    files: List[Dict[str, Any]],
    directories: List[Dict[str, Any]],
    is_root: bool,
) -> str:
    sections = [
        render_links("Files", files, True),
        render_links("Directories", directories, False),
    ]
    sections_str = "\n\n".join(s for s in sections if s)
    version = '---\nokf_version: "0.1"\n---\n\n' if is_root else ""
    return f"{version}{sections_str or '# Files'}\n"

def render_links(
    heading: str,
    links: List[Dict[str, Any]],
    include_description: bool,
) -> str:
    if not links:
        return ""
    links.sort(key=lambda x: x["href"])
    items = []
    for link_item in links:
        desc = link_item.get("description")
        href = link_item["href"]
        label = link_item["label"]
        link_str = f"- [{escape_label(label)}]({href})"
        if include_description and desc:
            items.append(f"{link_str} - {desc}")
        else:
            items.append(link_str)
    return f"# {heading}\n\n" + "\n".join(items)

def parse_frontmatter(
    content: str,
    file_path: str,
) -> Dict[str, Any]:
    match = re.match(r"^---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)", content)
    if not match:
        raise ValueError(f"{file_path} lacks YAML front matter.")

    block = match.group(1)
    try:
        fields = yaml.load(f"\n{block}", Loader=UniqueKeyLoader)
    except Exception as error:
        raise RuntimeError(
            f"{file_path} contains invalid YAML front matter: {error}"
        ) from error

    if not isinstance(fields, dict):
        raise ValueError(f"{file_path} YAML front matter must be a mapping.")

    description = fields.get("description")
    title = fields.get("title")

    usable_desc = usable_string(description)
    usable_title = usable_string(title)

    res = {}
    if usable_desc:
        res["description"] = usable_desc
    if usable_title:
        res["title"] = usable_title
    return res

async def read_text(backend: Any, file_path: str) -> str:
    if hasattr(backend, "read_raw"):
        res = backend.read_raw(file_path)
        if asyncio.iscoroutine(res):
            res = await res
        data = getattr(res, "data", None) or res.get("data")
        content = data.get("content") if data else None
        error = getattr(res, "error", None) or res.get("error")
    elif hasattr(backend, "aread"):
        res = await backend.aread(file_path, limit=1000000)
        fd = getattr(res, "file_data", None)
        content = fd.get("content") if fd else None
        error = getattr(res, "error", None)
    elif hasattr(backend, "read"):
        res = backend.read(file_path, limit=1000000)
        fd = getattr(res, "file_data", None)
        content = fd.get("content") if fd else None
        error = getattr(res, "error", None)
    else:
        raise ValueError("No read method on backend")

    if error:
        raise RuntimeError(f"Unable to read {file_path}: {error}")
    if content is None:
        raise RuntimeError(f"Unable to read {file_path}: no content")

    if isinstance(content, list):
        return "\n".join(content)
    return content

def read_text_sync(backend: Any, file_path: str) -> str:
    if hasattr(backend, "read"):
        res = backend.read(file_path, limit=1000000)
        fd = getattr(res, "file_data", None)
        content = fd.get("content") if fd else None
        error = getattr(res, "error", None)
    elif hasattr(backend, "read_raw"):
        res = backend.read_raw(file_path)
        data = getattr(res, "data", None) or res.get("data")
        content = data.get("content") if data else None
        error = getattr(res, "error", None) or res.get("error")
    else:
        raise ValueError("No read method on backend")

    if error:
        raise RuntimeError(f"Unable to read {file_path}: {error}")
    if content is None:
        raise RuntimeError(f"Unable to read {file_path}: no content")

    if isinstance(content, list):
        return "\n".join(content)
    return content

async def read_text_safe(backend: Any, file_path: str) -> Optional[str]:
    try:
        return await read_text(backend, file_path)
    except Exception:
        return None

def read_text_safe_sync(backend: Any, file_path: str) -> Optional[str]:
    try:
        return read_text_sync(backend, file_path)
    except Exception:
        return None

def entry_name(entry: Dict[str, Any]) -> str:
    path_str = entry.get("path", "")
    return posixpath.basename(path_str.rstrip("/"))

def escape_label(value: str) -> str:
    return value.replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")

def posix_join(base: str, child: str) -> str:
    base = base.replace("\\", "/")
    child = child.replace("\\", "/")
    if base.endswith("/"):
        return base + child.lstrip("/")
    return base + "/" + child.lstrip("/")

def usable_string(value: Any) -> Optional[str]:
    if not isinstance(value, str) or not value.strip():
        return None
    return value
