import io
import unittest
from unittest.mock import patch, MagicMock
import base64

import pymupdf
import pymupdf4llm

from markitdown import StreamInfo, MissingDependencyException
from src.markitdown_arch_plugin.converters.pymupdf4all_converter import PyMuPdfConverter, MISSING_DEPENDENCY_MESSAGE

class TestPyMuPdfConverter(unittest.TestCase):

    def setUp(self):
        self.converter = PyMuPdfConverter()

    def test_accepts_pdf_extension(self):
        stream_info = StreamInfo(filename="test.pdf", extension=".pdf")
        self.assertTrue(self.converter.accepts(io.BytesIO(b""), stream_info))

    def test_accepts_pdf_mimetype(self):
        stream_info = StreamInfo(mimetype="application/pdf")
        self.assertTrue(self.converter.accepts(io.BytesIO(b""), stream_info))

    def test_does_not_accept_other_extension(self):
        stream_info = StreamInfo(filename="test.txt", extension=".txt")
        self.assertFalse(self.converter.accepts(io.BytesIO(b""), stream_info))

    def test_does_not_accept_other_mimetype(self):
        stream_info = StreamInfo(mimetype="text/plain")
        self.assertFalse(self.converter.accepts(io.BytesIO(b""), stream_info))

    @patch('src.markitdown_arch_plugin.converters.pymupdf4all_converter._dependency_exc_info', None)
    @patch('pymupdf.open')
    @patch('pymupdf4llm.to_markdown')
    def test_convert_simple_pdf(self, mock_to_markdown, mock_pymupdf_open):
        mock_doc = MagicMock()
        mock_pymupdf_open.return_value = mock_doc
        mock_to_markdown.return_value = "## Test Markdown\nThis is a test."

        file_content = b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj 2 0 obj<</Type/Pages/Count 1/Kids[3 0 R]>>endobj 3 0 obj<</Type/Page/MediaBox[0 0 612 792]/Parent 2 0 R/Resources<</ProcSet[/PDF/Text]/Font<</F1 5 0 R>>>>/Contents 4 0 R>>endobj 4 0 obj<</Length 44>>stream\nBT/F1 24 Tf 100 700 Td(Hello World)TjET\nendstream 5 0 obj<</Type/Font/Subtype/Type1/Name/F1/BaseFont/Helvetica/Encoding/MacRomanEncoding>>endobj\nxref\n0 6\n0000000000 65535 f\n0000000009 00000 n\n0000000074 00000 n\n0000000157 00000 n\n0000000300 00000 n\n0000000390 00000 n\ntrailer<</Size 6/Root 1 0 R>>startxref\n492\n%%EOF"
        file_stream = io.BytesIO(file_content)
        stream_info = StreamInfo(filename="simple.pdf", extension=".pdf")

        result = self.converter.convert(file_stream, stream_info)

        mock_pymupdf_open.assert_called_once_with(stream=file_content, filetype="pdf")
        mock_to_markdown.assert_called_once_with(mock_doc, use_ocr=False, embed_images=True, header=False, footer=False)
        self.assertEqual(result.markdown, "## Test Markdown\nThis is a test.")
        mock_doc.close.assert_called_once()

    @patch('src.markitdown_arch_plugin.converters.pymupdf4all_converter._dependency_exc_info', None)
    @patch('pymupdf.open')
    @patch('pymupdf4llm.to_markdown')
    def test_convert_pdf_with_image(self, mock_to_markdown, mock_pymupdf_open):
        mock_doc = MagicMock()
        mock_pymupdf_open.return_value = mock_doc

        # Create a dummy image (1x1 black pixel PNG)
        dummy_image_data = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
        )
        encoded_image = base64.b64encode(dummy_image_data).decode('utf-8')
        expected_markdown = f"![image](data:image/png;base64,{encoded_image})"
        mock_to_markdown.return_value = expected_markdown

        file_content = b"dummy pdf content with image"
        file_stream = io.BytesIO(file_content)
        stream_info = StreamInfo(filename="image.pdf", extension=".pdf")

        result = self.converter.convert(file_stream, stream_info)

        mock_pymupdf_open.assert_called_once_with(stream=file_content, filetype="pdf")
        mock_to_markdown.assert_called_once_with(mock_doc, use_ocr=False, embed_images=True, header=False, footer=False)
        self.assertEqual(result.markdown, expected_markdown)
        mock_doc.close.assert_called_once()

    @patch('src.markitdown_arch_plugin.converters.pymupdf4all_converter._dependency_exc_info', None)
    @patch('pymupdf.open')
    @patch('pymupdf4llm.to_markdown')
    def test_convert_pdf_with_svg_drawing(self, mock_to_markdown, mock_pymupdf_open):
        mock_doc = MagicMock()
        mock_pymupdf_open.return_value = mock_doc

        # Simulate pymupdf4llm converting SVG to a PNG and embedding it as a data URL
        # Dummy 1x1 black pixel PNG
        dummy_png_data = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
        )
        encoded_png = base64.b64encode(dummy_png_data).decode('utf-8')
        expected_markdown = f"![drawing](data:image/png;base64,{encoded_png})"
        mock_to_markdown.return_value = expected_markdown

        file_content = b"dummy pdf content with svg drawing"
        file_stream = io.BytesIO(file_content)
        stream_info = StreamInfo(filename="drawing.pdf", extension=".pdf")

        result = self.converter.convert(file_stream, stream_info)

        mock_pymupdf_open.assert_called_once_with(stream=file_content, filetype="pdf")
        mock_to_markdown.assert_called_once_with(mock_doc, use_ocr=False, embed_images=True, header=False, footer=False)
        self.assertEqual(result.markdown, expected_markdown)
        mock_doc.close.assert_called_once()

    @patch('src.markitdown_arch_plugin.converters.pymupdf4all_converter._dependency_exc_info', None)
    @patch('pymupdf.open')
    @patch('pymupdf4llm.to_markdown')
    def test_convert_pdf_with_headers_footers(self, mock_to_markdown, mock_pymupdf_open):
        mock_doc = MagicMock()
        mock_pymupdf_open.return_value = mock_doc
        # Simulate pymupdf4llm removing headers/footers
        mock_to_markdown.return_value = "Content without headers or footers."

        file_content = b"dummy pdf content with headers and footers"
        file_stream = io.BytesIO(file_content)
        stream_info = StreamInfo(filename="headers_footers.pdf", extension=".pdf")

        result = self.converter.convert(file_stream, stream_info)

        mock_pymupdf_open.assert_called_once_with(stream=file_content, filetype="pdf")
        mock_to_markdown.assert_called_once_with(mock_doc, use_ocr=False, embed_images=True, header=False, footer=False)
        self.assertEqual(result.markdown, "Content without headers or footers.")
        mock_doc.close.assert_called_once()

    @patch('src.markitdown_arch_plugin.converters.pymupdf4all_converter._dependency_exc_info', new=(ImportError, ImportError("No module named 'pymupdf'"), None))
    def test_missing_dependency_exception(self):
        # _dependency_exc_info is directly patched with the tuple (type, value, traceback)

        file_stream = io.BytesIO(b"dummy content")
        stream_info = StreamInfo(filename="test.pdf", extension=".pdf")

        with self.assertRaises(MissingDependencyException) as cm:
            self.converter.convert(file_stream, stream_info)

        expected_message = MISSING_DEPENDENCY_MESSAGE.format(
            converter="PyMuPdfConverter",
            extension=".pdf",
            feature="pdf",
        )
        self.assertIn(expected_message, str(cm.exception))