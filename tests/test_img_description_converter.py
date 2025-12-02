import io
import os
from unittest.mock import MagicMock, patch

from markitdown import StreamInfo
from markitdown_arch_plugin.converters import ImageDescriptionsConverter


class TestImageDescriptionConverter:

    def test_accepts_delegation(self):
        # Arrange
        adapted_converter = MagicMock()
        adapted_converter.accepts.return_value = True

        converter = ImageDescriptionsConverter(adapted=adapted_converter)
        
        file_stream = io.BytesIO(b"dummy content")
        stream_info = StreamInfo(extension=".docx", mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document")

        # Act
        result = converter.accepts(file_stream, stream_info)

        # Assert
        adapted_converter.accepts.assert_called_once_with(file_stream, stream_info)
        assert result is True

    def test_accepts_delegation_false(self):
        # Arrange
        adapted_converter = MagicMock()
        adapted_converter.accepts.return_value = False

        converter = ImageDescriptionsConverter(adapted=adapted_converter)
        
        file_stream = io.BytesIO(b"dummy content")
        stream_info = StreamInfo(extension=".docx", mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document")

        # Act
        result = converter.accepts(file_stream, stream_info)

        # Assert
        adapted_converter.accepts.assert_called_once_with(file_stream, stream_info)
        assert result is False

    def test_accepts_no_adapted_converter(self):
        # Arrange
        converter = ImageDescriptionsConverter(adapted=None)
        
        file_stream = io.BytesIO(b"dummy content")
        stream_info = StreamInfo(extension=".docx", mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document")

        # Act
        result = converter.accepts(file_stream, stream_info)

        # Assert
        assert result is False

    def test_convert_missing_llm_config(self, monkeypatch):
        # Arrange
        adapted_converter = MagicMock()
        adapted_converter.convert.return_value.markdown = "![alt-text](image-path.png)"
        converter = ImageDescriptionsConverter(adapted=adapted_converter)

        file_stream = io.BytesIO(b"dummy content")
        stream_info = StreamInfo(extension=".md", mimetype="text/markdown")

        # Mock environment variables to be missing
        monkeypatch.setitem(os.environ, "MARKITDOWN_LLM_URL", "")
        monkeypatch.setitem(os.environ, "MARKITDOWN_LLM_API_KEY", "")
        monkeypatch.setitem(os.environ, "MARKITDOWN_LLM_MODEL", "")

        # Act
        result = converter.convert(file_stream, stream_info, keep_data_uris=True)

        # Assert
        assert "Please configure an OPENAI compatible API" in result.markdown
        adapted_converter.convert.assert_not_called()

    @patch('markitdown_arch_plugin.converters.img_description.OpenAI')
    @patch('markitdown_arch_plugin.converters.img_description.urllib.request.urlopen')
    def test_convert_with_llm_description(self, mock_urlopen, mock_openai, monkeypatch):
        # Arrange
        adapted_converter = MagicMock()
        adapted_converter.convert.return_value.markdown = "Some text with an image: ![alt-text](image-path.png)"
        converter = ImageDescriptionsConverter(adapted=adapted_converter)

        file_stream = io.BytesIO(b"dummy content")
        stream_info = StreamInfo(extension=".md", mimetype="text/markdown")

        # Mock environment variables for LLM
        monkeypatch.setitem(os.environ, "MARKITDOWN_LLM_URL", "http://localhost:8080")
        monkeypatch.setitem(os.environ, "MARKITDOWN_LLM_API_KEY", "test-key")
        monkeypatch.setitem(os.environ, "MARKITDOWN_LLM_MODEL", "test-model")

        # Mock OpenAI client and response
        mock_client_instance = MagicMock()
        mock_openai.return_value = mock_client_instance
        mock_client_instance.chat.completions.create.return_value.choices[0].message.content = "A detailed description of the image."

        # Mock urllib.request.urlopen to simulate image loading
        mock_urlopen.return_value.__enter__.return_value.read.return_value = b"image_data"
        # Act
        result = converter.convert(file_stream, stream_info, keep_data_uris=True)

        # Assert
        assert "Some text with an image: ![alt-text[^i_1]](image-path.png)" in result.markdown
        assert "[^i_1]: A detailed description of the image." in result.markdown
        adapted_converter.convert.assert_called_once()
        mock_openai.assert_called_once_with(base_url="http://localhost:8080", api_key="test-key")
        mock_client_instance.chat.completions.create.assert_called_once()

    @patch('markitdown_arch_plugin.converters.img_description.OpenAI')
    def test_llm_describe_image_data_uri(self, mock_openai, monkeypatch):
        # Arrange
        converter = ImageDescriptionsConverter(adapted=MagicMock())

        # Mock environment variables for LLM
        monkeypatch.setitem(os.environ, "MARKITDOWN_LLM_URL", "http://localhost:8080")
        monkeypatch.setitem(os.environ, "MARKITDOWN_LLM_API_KEY", "test-key")
        monkeypatch.setitem(os.environ, "MARKITDOWN_LLM_MODEL", "test-model")

        # Mock OpenAI client and response
        mock_client_instance = MagicMock()
        mock_openai.return_value = mock_client_instance
        mock_client_instance.chat.completions.create.return_value.choices[0].message.content = "A detailed description."

        # Test Data URI
        image_ref_data_uri = MagicMock()
        image_ref_data_uri.group.side_effect = ["alt-data", "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="]
        result_data_uri = converter._llm_describe_image(image_ref_data_uri, 1, "http://localhost:8080", "test-key", "test-model", "prompt", True)
        assert "![alt-data[^i_1]](data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=)" in result_data_uri
        assert "[^i_1]: A detailed description." in result_data_uri
        mock_openai.assert_called_with(base_url="http://localhost:8080", api_key="test-key")
        mock_client_instance.chat.completions.create.assert_called_once()
        mock_client_instance.chat.completions.create.reset_mock()

    @patch('markitdown_arch_plugin.converters.img_description.OpenAI')
    @patch('markitdown_arch_plugin.converters.img_description.urllib.request.urlopen')
    def test_llm_describe_image_remote_url(self, mock_urlopen, mock_openai, monkeypatch):
        # Arrange
        converter = ImageDescriptionsConverter(adapted=MagicMock())

        # Mock environment variables for LLM
        monkeypatch.setitem(os.environ, "MARKITDOWN_LLM_URL", "http://localhost:8080")
        monkeypatch.setitem(os.environ, "MARKITDOWN_LLM_API_KEY", "test-key")
        monkeypatch.setitem(os.environ, "MARKITDOWN_LLM_MODEL", "test-model")

        # Mock OpenAI client and response
        mock_client_instance = MagicMock()
        mock_openai.return_value = mock_client_instance
        mock_client_instance.chat.completions.create.return_value.choices[0].message.content = "A detailed description."

        # Test Remote URL
        mock_urlopen.return_value.__enter__.return_value.read.return_value = b"remote_image_data"
        image_ref_remote = MagicMock()
        image_ref_remote.group.side_effect = ["alt-remote", "http://example.com/image.png"]
        result_remote = converter._llm_describe_image(image_ref_remote, 2, "http://localhost:8080", "test-key", "test-model", "prompt", True)
        assert "![alt-remote[^i_2]](http://example.com/image.png)" in result_remote
        assert "[^i_2]: A detailed description." in result_remote
        mock_urlopen.assert_called_once_with("http://example.com/image.png")
        mock_client_instance.chat.completions.create.assert_called_once()
        mock_client_instance.chat.completions.create.reset_mock()
        mock_urlopen.reset_mock()

    @patch('markitdown_arch_plugin.converters.img_description.OpenAI')
    @patch('markitdown_arch_plugin.converters.img_description.urllib.request.urlopen', side_effect=Exception("Simulated URL error"))
    @patch('builtins.open')
    @patch('os.path.exists', return_value=True)
    def test_llm_describe_image_local_file(self, mock_exists, mock_open, mock_urlopen, mock_openai, monkeypatch):
        # Arrange
        converter = ImageDescriptionsConverter(adapted=MagicMock())

        # Mock environment variables for LLM
        monkeypatch.setitem(os.environ, "MARKITDOWN_LLM_URL", "http://localhost:8080")
        monkeypatch.setitem(os.environ, "MARKITDOWN_LLM_API_KEY", "test-key")
        monkeypatch.setitem(os.environ, "MARKITDOWN_LLM_MODEL", "test-model")

        # Mock OpenAI client and response
        mock_client_instance = MagicMock()
        mock_openai.return_value = mock_client_instance
        mock_client_instance.chat.completions.create.return_value.choices[0].message.content = "A detailed description."

        # Test Local File
        mock_file_handle = MagicMock()
        mock_file_handle.read.return_value = b"local_image_data"
        mock_open.return_value.__enter__.return_value = mock_file_handle
        image_ref_local = MagicMock()
        image_ref_local.group.side_effect = ["alt-local", "local/image.jpg"]
        result_local = converter._llm_describe_image(image_ref_local, 3, "http://localhost:8080", "test-key", "test-model", "prompt", True)
        assert "![alt-local[^i_3]](local/image.jpg)" in result_local
        assert "[^i_3]: A detailed description." in result_local
        mock_open.assert_called_once_with("local/image.jpg", "rb")
        mock_client_instance.chat.completions.create.assert_called_once()
        mock_client_instance.chat.completions.create.reset_mock()
        mock_open.reset_mock()

    @patch('markitdown_arch_plugin.converters.img_description.OpenAI')
    @patch('markitdown_arch_plugin.converters.img_description.urllib.request.urlopen')
    def test_convert_keep_data_uris_false(self, mock_urlopen, mock_openai, monkeypatch):
        # Arrange
        adapted_converter = MagicMock()
        adapted_converter.convert.return_value.markdown = "Some text with an image: ![alt-text](http://example.com/image.png)"
        converter = ImageDescriptionsConverter(adapted=adapted_converter)

        file_stream = io.BytesIO(b"dummy content")
        stream_info = StreamInfo(extension=".md", mimetype="text/markdown")

        # Mock environment variables for LLM
        monkeypatch.setitem(os.environ, "MARKITDOWN_LLM_URL", "http://localhost:8080")
        monkeypatch.setitem(os.environ, "MARKITDOWN_LLM_API_KEY", "test-key")
        monkeypatch.setitem(os.environ, "MARKITDOWN_LLM_MODEL", "test-model")

        # Mock OpenAI client and response
        mock_client_instance = MagicMock()
        mock_openai.return_value = mock_client_instance
        mock_client_instance.chat.completions.create.return_value.choices[0].message.content = "A detailed description of the image."

        # Mock urllib.request.urlopen to simulate image loading
        mock_urlopen.return_value.__enter__.return_value.read.return_value = b"image_data"

        # Act
        result = converter.convert(file_stream, stream_info, keep_data_uris=False)

        # Assert
        assert "![alt-text[^i_1]](data: ... )" in result.markdown
        assert "[^i_1]: A detailed description of the image." in result.markdown
        adapted_converter.convert.assert_called_once()
        mock_openai.assert_called_once_with(base_url="http://localhost:8080", api_key="test-key")
        mock_client_instance.chat.completions.create.assert_called_once()