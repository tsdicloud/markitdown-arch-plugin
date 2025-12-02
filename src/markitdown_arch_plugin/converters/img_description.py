import base64
import urllib.request
from urllib.parse import urlparse
import logging
import mimetypes
import re
import os
from io import BytesIO
from typing import Any, BinaryIO, Match
from openai import OpenAI, OpenAIError


from markitdown import (
    MarkItDown,
    DocumentConverter,
    DocumentConverterResult,
    StreamInfo,
    MissingDependencyException,
)

logger = logging.getLogger(__name__)

# Regex to find image references: ![alt-text](image-path)
# Group 1: Full match
# Group 2: Alt text
# Group 3: Image path
IMAGE_REGEX = re.compile(r"!\[(.*?)\]\((.*?)\)")

class ImageDescriptionsConverter(DocumentConverter):
    """
    A converter that adapts another converter, finds image references in the
    generated markdown, adds LLM-generated descriptions as footnotes.
    """

    def __init__(self, adapted: DocumentConverter):
        self._adapted = adapted
        self._img_count = 0

    def accepts(
        self,
        file_stream: BinaryIO,
        stream_info: StreamInfo,
        **kwargs: Any,
    ) -> bool:
        logger.debug(f"ImageDescriptionsConverter.accepts called with stream_info: {stream_info}, kwargs: {kwargs}")
        if self._adapted:
            result = self._adapted.accepts(file_stream, stream_info, **kwargs)
            logger.debug(f"Adapted converter accepts result: {result}")
            return result

        logger.debug("No adapted converter, returning False")
        return False

    def _llm_describe_image(self,
                            image_ref: Match,
                            count: int,
                            llm_url: str,
                            llm_api_key: str, 
                            llm_model: str,
                            llm_prompt: str,
                            keep_data_uris: bool) -> str:
        """
        Try to load the referenced image and ask a multi modal, OpenAI API compatible LLM
        to describe it.

        Put the description as a footnote close to the current image to allow for complex
        formatted markdown descriptions with sectionmarks, emphasizes etc.
        """
        caption = image_ref.group(1)
        img_url = image_ref.group(2)

        img_data = None
        parsed_url = urlparse(img_url)
        if parsed_url.scheme == 'data':
            # this is already an "inlined" image - pass data directly on to LLM
            img_data = img_url
        else:
            image_content = None
            try:
                # try to read from network via url
                with urllib.request.urlopen(img_url) as response:
                    image_content = response.read()
            except Exception as e:
                logger.debug(f"Could not load image from URL {img_url}: {e}")
                # not a valid remote url, so try local
                try:
                    with open(img_url, "rb") as localfile:
                        image_content = localfile.read()
                except Exception as e:
                    logger.warning(f"Could not load image from {img_url}: {e}")
                    return "" # Return empty string if image cannot be loaded
            
            if image_content:
                # transform file image content into a data url
                base64_image = base64.b64encode(image_content).decode("utf-8")
                content_type, _ = mimetypes.guess_type(img_url)
                if not content_type:
                    content_type = "application/octet-stream"
                img_data = f"data:{content_type};base64,{base64_image}"
            
        if not img_data:
            # Return empty string if image_content is still None
            return "" 
        # Prepare the OpenAI API request
        messages = [
        {
            "role": "system",
            "content": [
                {
                    "type": "text",
                    "text": f"{llm_prompt}"
                },
            ],
        },
        {
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": "Describe the image"
                },
                {
                    "type": "image_url",
                    "image_url":  {
                        "url": f"{img_data}",
                    }
                }
            ],
        }]

        # Call the OpenAI API
        try:
            client = OpenAI(base_url=llm_url, api_key=llm_api_key)
            chat_response = client.chat.completions.create(model=llm_model, messages=messages)
            description = chat_response.choices[0].message.content.replace('\n', '\n\t') # add footnote one tab indented
            if (keep_data_uris):
                img_markdown = f"![{caption}[^i_{count}]]({img_url})\n\n[^i_{count}]: {description}"
            else:
                img_markdown = f"![{caption}[^i_{count}]](data: ... )\n\n[^i_{count}]: {description}"
        except OpenAIError as e:
            logging.warning("Image interpretation error" + str(e))
            if (keep_data_uris):
                img_markdown = "![{caption}  (no AI mm result)]({img_url})"
            else:
                img_markdown = f"![{caption} (no AI mm result)](data: ... )"

        return img_markdown


    def convert(
        self,
        file_stream: BinaryIO,
        stream_info: StreamInfo,
        **kwargs: Any,
    ) -> DocumentConverterResult:
        """
        Converts with adapted converter, finds image references in markdown, 
        and adds LLM-generated descriptions for them
        """
        llm_url = kwargs.get("llm_url", os.getenv("MARKITDOWN_LLM_URL", None))
        llm_api_key = kwargs.get("llm_api_key", os.getenv("MARKITDOWN_LLM_API_KEY", None))
        llm_model = kwargs.get("llm_model", os.getenv("MARKITDOWN_LLM_MODEL", None))

        if not (llm_url and llm_api_key and llm_model):
            return DocumentConverterResult(markdown="__Please configure an OPENAI compatible API with MARKITDOWN_LLM_URL, MARKITDOWN_LLM_API_KEY, MARKITDOWN_LLM_MODEL env variables__")

        llm_img_prompt = kwargs.get("llm_prompt", "You are an IT architect interpreting images in an IT system architecture specification. Use professional IT language. Your content description should be exact and as complete as possible, but NOT invent facts to fill gaps or to fix inconsistencies.")

        requested_keep_data_uris = kwargs['keep_data_uris']
        kwargs['keep_data_uris'] = True
        document = self._adapted.convert(file_stream, stream_info=stream_info, **kwargs)

        self._img_count = 0
        def _llm_describe_image_with_count(match) -> str:
            self._img_count += 1
            # due to api description of re.sub, in case of a function delivering a replacement value,
            # backslashes need to be replaced by double backslashes
            img_description = self._llm_describe_image(match,
                                self._img_count,
                                llm_url=llm_url,
                                llm_api_key=llm_api_key, 
                                llm_model=llm_model,
                                llm_prompt=llm_img_prompt,
                                keep_data_uris=requested_keep_data_uris).replace('\\', r'\\')
            return img_description

        result_with_img_descriptions = re.sub(IMAGE_REGEX, 
                                            _llm_describe_image_with_count,
                                            document.markdown)
        return DocumentConverterResult(markdown=result_with_img_descriptions)
                    
