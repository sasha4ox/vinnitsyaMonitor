import asyncio
from types import SimpleNamespace

from vinnytsia_monitor.albums import AlbumAssembler
from vinnytsia_monitor.media import post_content, visual_attachments


class MessageMediaPhoto:
    pass


class MessageMediaWebPage:
    pass


class MessageMediaDocument:
    def __init__(self, attributes, mime_type="application/octet-stream"):
        self.document = SimpleNamespace(attributes=list(attributes), mime_type=mime_type)


class DocumentAttributeVideo:
    pass


class DocumentAttributeAnimated:
    pass


class DocumentAttributeImageSize:
    pass


class DocumentAttributeSticker:
    pass


class DocumentAttributeAudio:
    pass


def _message(message_id, text="", media=None):
    return SimpleNamespace(id=message_id, raw_text=text, media=media)


def test_album_caption_is_kept_with_photos_and_video_in_order():
    photo = MessageMediaPhoto()
    video = MessageMediaDocument([DocumentAttributeVideo()], "video/mp4")

    text, media = post_content([
        _message(2, "", photo),
        _message(1, "Тривога у Вінниці", video),
    ])

    assert text == "Тривога у Вінниці"
    assert media == [video, photo]


def test_preview_sticker_and_voice_are_not_attachments():
    text, media = post_content([
        _message(1, "Вінниця", MessageMediaWebPage()),
        _message(2, "", MessageMediaDocument(
            [DocumentAttributeSticker(), DocumentAttributeImageSize()],
            "image/webp",
        )),
        _message(3, "", MessageMediaDocument([DocumentAttributeAudio()], "audio/ogg")),
        _message(4, "", MessageMediaDocument([], "application/pdf")),
    ])

    assert text == "Вінниця"
    assert media == []


def test_gif_and_image_file_are_attachments():
    gif = MessageMediaDocument([DocumentAttributeAnimated()], "video/mp4")
    image = MessageMediaDocument([], "image/jpeg")

    assert visual_attachments(_message(1, media=gif)) == [gif]
    assert visual_attachments(_message(2, media=image)) == [image]
    assert visual_attachments(_message(3)) == []


def test_album_assembler_waits_until_the_group_settles():
    asyncio.run(_wait_for_one_group())


async def _wait_for_one_group():
    published = []
    ready = asyncio.Event()

    async def on_ready(_key, messages):
        published.append([message.id for message in messages])
        ready.set()

    assembler = AlbumAssembler(0.05, on_ready)
    assembler.add((5, 9), SimpleNamespace(id=3))
    await asyncio.sleep(0.02)
    assembler.add((5, 9), SimpleNamespace(id=1))
    await asyncio.wait_for(ready.wait(), timeout=1)

    assert published == [[1, 3]]


def test_album_assembler_keeps_separate_groups_apart():
    asyncio.run(_two_groups())


async def _two_groups():
    published = []
    ready = asyncio.Event()

    async def on_ready(_key, messages):
        published.append([message.id for message in messages])
        if len(published) == 2:
            ready.set()

    assembler = AlbumAssembler(0.05, on_ready)
    assembler.add((1, 1), SimpleNamespace(id=1))
    assembler.add((1, 2), SimpleNamespace(id=2))
    await asyncio.wait_for(ready.wait(), timeout=1)

    assert sorted(published) == [[1], [2]]
