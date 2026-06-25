# SPDX-FileCopyrightText: 2025-present tsdicloud <tsdicloud@magenta.de>
#
# SPDX-License-Identifier: MIT
from pathlib import Path
from typing import BinaryIO, Any, Optional

from markitdown import (
    MarkItDown,
    PRIORITY_SPECIFIC_FILE_FORMAT
)
from markitdown.converters import DocxConverter

from markitdown_arch_plugin.converters import (
    ImageDescriptionsConverter,
    PyMuPdfConverter
)


__plugin_interface_version__ = (
    1
)

def register_converters(markitdown: MarkItDown, **kwargs):
    """
    Called during construction of MarkItDown instances to register converters provided by plugins.
    """
    # priority = -1.0 overrides default registrations of markitdown default converters
    markitdown.register_converter(ImageDescriptionsConverter(DocxConverter()), priority=-1.0)  # this overrides default
    markitdown.register_converter(ImageDescriptionsConverter(PyMuPdfConverter()), priority=-1.0)  # this overrides default

