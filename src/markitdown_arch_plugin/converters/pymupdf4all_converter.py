import io
import sys
import os
from pathlib import Path
from typing import BinaryIO, Any, Optional

from markitdown import (
    DocumentConverter,
    DocumentConverterResult,
    StreamInfo,
    MissingDependencyException,
)

MISSING_DEPENDENCY_MESSAGE = """{converter} recognized the input as a potential {extension} file, but the dependencies needed to read {extension} files have not been installed. To resolve this error, include the optional dependency [{feature}] or [all] when installing MarkItDown. For example:

* pip install markitdown[{feature}]
* pip install markitdown[all]
* pip install markitdown[{feature}, ...]
* etc."""

__plugin_interface_version__ = 1

# Try loading optional (but in this case, required) dependencies
# Save reporting of any exceptions for later
_dependency_exc_info = None
try:
    import pymupdf
    import pymupdf.layout
    import pymupdf4llm
except ImportError:
    # Preserve the error and stack trace for later
    _dependency_exc_info = sys.exc_info()


ACCEPTED_MIME_TYPE_PREFIXES = [
    "application/pdf",
    "application/x-pdf",
]

ACCEPTED_FILE_EXTENSIONS = [".pdf"]

class PyMuPdfConverter(DocumentConverter):
    """
    Converts PDFs to Markdown using PyMuPDF4llm in `pymupdf-layout` mode.
    
    Headers and footers are removed as they usually are irrelevant for tech
    specifications or the information could easily added to a prompt _once_
    instead of on each page.
    """
    def accepts(
        self,
        file_stream: BinaryIO,
        stream_info: StreamInfo,
        **kwargs: Any,
    ) -> bool:
        mimetype = (stream_info.mimetype or "").lower()
        extension = (stream_info.extension or "").lower()

        if extension in ACCEPTED_FILE_EXTENSIONS:
            return True

        for prefix in ACCEPTED_MIME_TYPE_PREFIXES:
            if mimetype.startswith(prefix):
                return True

        return False

    def convert(
        self,
        file_stream: BinaryIO,
        stream_info: StreamInfo,
        images_output_dir: Optional[str] = None,
        **kwargs: Any,
    ) -> DocumentConverterResult:
        # Check the dependencies
        if _dependency_exc_info is not None:
            raise MissingDependencyException(
                MISSING_DEPENDENCY_MESSAGE.format(
                    converter=type(self).__name__,
                    extension=".pdf",
                    feature="pdf",
                )
            ) from _dependency_exc_info[
                1
            ].with_traceback(  # type: ignore[union-attr]
                _dependency_exc_info[2]
            )

        assert isinstance(file_stream, io.IOBase)  # for mypy

        text = ""
        try:
            doc = pymupdf.open(stream=file_stream.read(), filetype="pdf")
            text = pymupdf4llm.to_markdown(doc, 
                                            use_ocr=False,
                                            embed_images=True,
                                            header=False, 
                                            footer=False)
        finally:
            doc.close()

        result = DocumentConverterResult(markdown=text)
        return result
