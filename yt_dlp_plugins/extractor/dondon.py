import json
import re
import uuid

from yt_dlp.extractor.common import ExtractorError, InfoExtractor
from yt_dlp.utils import (
    extract_attributes,
    get_element_by_class,
    get_element_html_by_class,
    get_elements_by_class,
    get_elements_html_by_class,
    int_or_none,
    parse_bitrate,
    parse_duration,
)


class DondonTrackIE(InfoExtractor):
    _VALID_URL = r'''(?x)https?://(?:www\.)?dondon\.channel/
                    (?:
                        tracks?/(?P<id>[0-9a-z]+)|
                        @(?P<uploader>[\w-]+)/(?P<slug>[\w-]+)
                    )/?(?:[?#]|$)'''
    _TESTS = [
        {
            # Download available
            'url': 'https://dondon.channel/@multieyedcreaturee/staticsnow',
            'md5': '7c56229fa5c5aa221d1dc2642d313e6c',
            'info_dict': {
                'id': '01mb0bf693vahgnydyydafww2q',
                'ext': 'mp3',
                'title': 'look at the static snow',
                'description': 'amiga .mod for battle of the bits advent calendar; slightly remastered',
                'uploader': 'multieyedcreaturee',
                'uploader_url': 'https://dondon.channel/@multieyedcreaturee',
                'view_count': int,
                'duration': 118,
                'thumbnail': 'https://dondon.channel/album_default.png',
                'artists': ['uart'],
            },
        },
        {
            # Download not available; on-site preview download only
            'url': 'https://dondon.channel/@kula/ghettout-4x4-bassline',
            'md5': '771df79534bb9f9f7b9805c45a692e96',
            'info_dict': {
                'id': '01mawvs8f85zdkbr1v7kxtc5jc',
                'ext': 'ogg',
                'title': 'ghettout (4x4 bassline remix)',
                'uploader': 'kulaphantasy [DJ NEYUKI]',
                'uploader_url': 'https://dondon.channel/@kula',
                'view_count': int,
                'duration': 257,
                'thumbnail': 'https://media.dondon.channel/storage/covers/yyWq7M8Gw2T5r5PxzM5HSrLzpcnH20eeC8x4mxAu.webp',
                'artists': ['kulaphantasy [DJ NEYUKI]'],
            },
        },
        {
            # Link-only track
            'url': 'https://dondon.channel/track/01mb0vb6enfw3f7wnyfsesbhmg',
            'md5': '75aec8f70f1986887218ef2118dedfd0',
            'info_dict': {
                'id': '01mb0vb6enfw3f7wnyfsesbhmg',
                'ext': 'mp3',
                'title': 'pivot',
                'uploader': 'multieyedcreaturee',
                'uploader_url': 'https://dondon.channel/@multieyedcreaturee',
                'view_count': int,
                'duration': 12,
                'thumbnail': 'https://dondon.channel/album_default.png',
                'artists': ['multieyedcreaturee'],
            },
        },
    ]

    def _real_extract(self, url):
        track_id, username, slug = self._match_valid_url(url).group('id', 'uploader', 'slug')
        display_id = track_id or f'{username}/{slug}'
        webpage = self._download_webpage(url, display_id)

        lq_url = self._html_search_meta('og:audio', webpage)

        if not track_id:
            track_id_match = re.match('https?://media.dondon.channel/storage/audio/(?P<id>[a-z0-9]+).ogg', lq_url)
            if not track_id_match:
                raise ExtractorError('Unable to extract track ID')
            track_id = track_id_match.group('id')

        thumbnail = self._og_search_thumbnail(webpage)

        music_player_element = get_element_html_by_class('music-player', webpage)
        if music_player_element:
            music_player_attrs = extract_attributes(music_player_element)
        else:
            self.report_warning('unable to extract music player data')
            music_player_attrs = {}

        title = music_player_attrs.get('meta-title') or self._og_search_title(webpage)
        # og:description is "by (artist)"; trimming the first 3 characters strips the prefix
        artist = music_player_attrs.get('meta-artist') or self._og_search_description(webpage)[3:]

        description = self._html_search_regex(
            r'<div class="data-row">\s+<b class="[^"]+">description</b><br>([^<]+)</div>',
            webpage, 'description', default=None, fatal=False)

        view_count = int_or_none(
            self._search_regex(
                r'<div class="float-right">[^<]+<span class="s">[^<]+<img class="icon" src="https://dondon.channel/silk/ear_listen.png">\s+([0-9]+)[^<]+</span>',
                webpage, 'view_count', fatal=False))
        like_count = int_or_none(get_element_by_class('like-count', webpage))
        save_count = int_or_none(get_element_by_class('download-count', webpage))

        orig_ext = None
        _orig_rate = None
        orig_bitrate = None
        _orig_channels = None
        _orig_size_str = None
        length = None
        _relative_timestamp = None

        original_file_meta = None
        for row in get_elements_html_by_class('data-row', webpage):
            if get_element_by_class('ib', row) == 'original file':
                original_file_meta = get_element_by_class('data-text', row)
                break

        if original_file_meta:
            try:
                orig_ext, _orig_rate, orig_bitrate, _orig_channels, _orig_size_str, length, _relative_timestamp = (
                    get_elements_by_class('s', original_file_meta)
                )
            except ValueError:  # too many values to unpack
                self.report_warning('unable to extract original file metadata')

        uploader = self._search_regex(
            r'<div class="[^"]+">\s+<b>(?P<name>[^<]+)</b>\s+<a (class="[^"]+"\s+)?href="https://dondon.channel/@[^"]+"',
            webpage, 'uploader name', fatal=False, group='name')
        if not username:
            username = self._search_regex(
                r'<div class="[^"]+">\s+<b>[^<]+</b>\s+<a (class="[^"]+"\s+)?href="https://dondon.channel/@(?P<username>[^"]+)"',
                webpage, 'uploader username', fatal=False, group='username')
        uploader_url = f'https://dondon.channel/@{username}'

        formats = [
            {
                'url': lq_url,
                'ext': 'ogg',
                'format_id': 'http-opus',
                'format_note': 'On-site preview',
                'abr': 90,
                'acodec': 'opus',
                'vcodec': 'none',
            },
            {
                'url': f'https://dondon.channel/track/{track_id}/download',
                'ext': orig_ext,
                'quality': 10,
                'format_id': 'download',
                'format_note': 'Original',
                'abr': parse_bitrate(orig_bitrate),
                'vcodec': 'none',
            },
        ]
        self._check_formats(formats, track_id)

        return {
            'id': track_id,
            'title': title,
            'artists': [artist],  # TODO: split collabs
            'description': description,
            'thumbnail': thumbnail,
            'formats': formats,
            'duration': parse_duration(length),
            'view_count': view_count,
            'like_count': like_count,
            'save_count': save_count,
            'uploader': uploader,
            'uploader_url': uploader_url,
        }


class DondonPlaylistIE(InfoExtractor):
    _VALID_URL = r'https?://(?:www\.)?dondon\.channel/playlist/(?P<id>[a-z0-9\-]+)'
    _TESTS = [
        {
            'url': 'https://dondon.channel/playlist/01maz5c0n2xjc27chk1d30pjz1',
            'info_dict': {
                'id': '01maz5c0n2xjc27chk1d30pjz1',
                'title': 'honestly ❆',
            },
            'playlist_count': 2,
        },
    ]

    def _real_extract(self, url):
        playlist_id = self._match_id(url)

        webpage = self._download_webpage(url, playlist_id)
        play_all = get_element_html_by_class('play-all', webpage)
        play_all_attrs = extract_attributes(play_all)

        if not play_all_attrs or 'data-tracks' not in play_all_attrs:
            raise ExtractorError('Failed to get playlist tracklist')

        tracks = json.loads(play_all_attrs['data-tracks'])

        title = self._html_search_regex(r'<h2 class="[^"]+">(.+?)</h2>', webpage, 'title', fatal=False)
        if not title:
            title = self._html_extract_title(webpage)

        entries = []
        for track in tracks:
            formats = [
                {
                    'url': track['src'],
                    'ext': 'ogg',
                    'format_id': 'http-opus',
                    'format_note': 'On-site preview',
                    'abr': 90,
                    'acodec': 'opus',
                    'vcodec': 'none',
                },
                {
                    'url': f"https://dondon.channel/track/{track['id']}/download",
                    'quality': 10,
                    'format_id': 'download',
                    'format_note': 'Original',
                    'vcodec': 'none',
                },
            ]
            self._check_formats(formats, track['id'])

            entries.append(
                {
                    'id': track['id'],
                    'title': track['title'],
                    'artists': [track['artist']],
                    'url': track['url'],
                    'thumbnail': track['cover'],
                    'formats': formats,
                },
            )

        return self.playlist_result(
            entries,
            playlist_id=playlist_id,
            playlist_title=title,
        )


class DondonPreviewIE(InfoExtractor):
    _VALID_URL = r'https?://(?:www\.)?dondon\.channel/p/(?P<id>[a-z0-9\-]+)'
    _TESTS = [
        {
            'url': 'https://dondon.channel/p/01mb1sdy6sb944fjpdas11snfd',
            'info_dict': {
                'id': '01mb1sdy6sb944fjpdas11snfd',
                'title': 'test',
            },
            'playlist_count': 2,
        },
    ]

    def _real_extract(self, url):
        preview_id = self._match_id(url)

        webpage = self._download_webpage(url, preview_id)

        title = self._html_search_regex(r'<h2 class="[^"]+">(.+?)</h2>', webpage, 'title', fatal=False)
        if not title:
            title = self._html_extract_title(webpage)

        players = get_elements_html_by_class('music-player', webpage)

        entries = []
        for player in players:
            track = json.loads(extract_attributes(player)["data-queue-item"])
            formats = [
                {
                    'url': track['src'],
                    'ext': 'ogg',
                    'format_id': 'http-opus',
                    'format_note': 'On-site preview',
                    'abr': 90,
                    'acodec': 'opus',
                    'vcodec': 'none',
                },
                {
                    'url': f"https://dondon.channel/track/{track['id']}/download",
                    'quality': 10,
                    'format_id': 'download',
                    'format_note': 'Original',
                    'vcodec': 'none',
                },
                {
                    'url': f"https://dondon.channel/p/{preview_id}/{track['id']}/download",
                    'quality': 10,
                    'format_id': 'download',
                    'format_note': 'Original',
                    'vcodec': 'none',
                },
            ]
            self._check_formats(formats, track['id'])

            entries.append(
                {
                    'id': track['id'],
                    'title': track['title'],
                    'artists': [track['artist']],
                    'url': track['url'],
                    'thumbnail': track['cover'],
                    'formats': formats,
                },
            )

        return self.playlist_result(
            entries,
            playlist_id=preview_id,
            playlist_title=title,
        )


class DondonProfileIE(InfoExtractor):
    _VALID_URL = r'https?://(?:www\.)?dondon\.channel/@(?P<username>[^/]+)/?$'
    _TESTS = [
        {
            'url': 'https://dondon.channel/@multieyedcreaturee',
            'info_dict': {
                'id': 'multieyedcreaturee',
                'title': 'multieyedcreaturee',
            },
            'playlist_mincount': 2,
        },
    ]

    def _real_extract(self, url):
        username = self._match_valid_url(url).group('username')
        webpage = self._download_webpage(url, username)

        title = self._html_search_regex(r'<h2 class="[^"]+">(.+?)</h2>', webpage, 'title', fatal=False)
        if not title:
            title = self._html_extract_title(webpage)

        players = get_elements_html_by_class('music-player', webpage)

        entries = []
        for player in players:
            track = json.loads(extract_attributes(player)["data-queue-item"])
            formats = [
                {
                    'url': track['src'],
                    'ext': 'ogg',
                    'format_id': 'http-opus',
                    'format_note': 'On-site preview',
                    'abr': 90,
                    'acodec': 'opus',
                    'vcodec': 'none',
                },
                {
                    'url': f"https://dondon.channel/track/{track['id']}/download",
                    'quality': 10,
                    'format_id': 'download',
                    'format_note': 'Original',
                    'vcodec': 'none',
                },
            ]
            self._check_formats(formats, track['id'])

            entries.append(
                {
                    'id': track['id'],
                    'title': track['title'],
                    'artists': [track['artist']],
                    'url': track['url'],
                    'thumbnail': track['cover'],
                    'formats': formats,
                },
            )

        return self.playlist_result(
            entries,
            playlist_id=username,
            playlist_title=title,
        )


class DondonLivestreamIE(InfoExtractor):
    _VALID_URL = r'https?://(?:www\.)?dondon\.channel/live/@(?P<username>[a-z0-9\-]+)'
    _TESTS = [
        {
            'url': 'https://dondon.channel/live/@dog',
            'info_dict': {
                'id': '01mb0zve9c05p37xwd7kq53gjz',
                'ext': 'mp4',
                'title': '24/7 underground radio',
                'channel': 'karuma',
                'channel_url': 'https://dondon.channel/@dog',
                'timestamp': 1798550960000,
            },
            'params': {
                # m3u8 download
                'skip_download': True,
            },
            'skip': 'Livestream',
        },
    ]

    def _real_extract(self, url):
        username = self._match_valid_url(url).group('username')
        webpage = self._download_webpage(url, username)

        live_screen = get_element_html_by_class('live-screen', webpage)
        if not live_screen:
            raise ExtractorError('Failed to get livestream data')
        live_screen_attrs = extract_attributes(live_screen)
        if not live_screen_attrs:
            raise ExtractorError('Failed to get livestream container attributes')
        live_data = json.loads(live_screen_attrs['data-live-channel'])

        formats = self._extract_m3u8_formats(live_data['hls'], username)

        return {
            'id': live_data['id'],
            'title': live_data.get('title') or self._html_extract_title(webpage),
            'timestamp': live_data.get('startedAt'),
            'channel': live_data.get('dj'),
            'channel_url': f'https://dondon.channel/@{username}',
            'formats': formats,
            'is_live': True,
        }
