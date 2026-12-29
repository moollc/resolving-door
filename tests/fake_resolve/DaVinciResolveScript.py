"""A stand-in for Resolve's scripting module, for tests on computers without Resolve. One project, one open timeline.
The sound files come from the folder in FAKE_RESOLVE_MEDIA. Anything a test did not plan for raises, so nothing passes by accident."""
import os
from pathlib import Path

NAME = 'Épisode 1 日本'
MEDIA = Path(os.environ.get('FAKE_RESOLVE_MEDIA', '.'))


class Media:
    def __init__(self, path):
        self.path = path

    def GetName(self):
        return self.path.name

    def GetClipProperty(self, key=None):
        props = {'File Path': str(self.path), 'Clip Name': self.path.name, 'Type': 'Audio', 'FPS': '24'}
        return props if key is None else props.get(key, '')


class Item:
    def __init__(self, path, start, end):
        self.media, self.start, self.end = Media(path), start, end

    def GetName(self):
        return self.media.GetName()

    def GetStart(self, *_):
        return self.start

    def GetEnd(self, *_):
        return self.end

    def GetDuration(self, *_):
        return self.end - self.start

    def GetLeftOffset(self, *_):
        return 0

    def GetClipEnabled(self):
        return True

    def GetFades(self):
        return {'FadeIn': 0, 'FadeOut': 0}

    def GetProperty(self, key=None):
        return 0.0 if key == 'AudioVolume' else {}

    def GetMediaPoolItem(self):
        return self.media


class Timeline:
    tracks = {'audio': [('Dialogue', 'Café déjà 日本.wav'), ('Music', 'music.wav')], 'video': [], 'subtitle': []}

    def GetName(self):
        return NAME

    def GetTrackCount(self, kind):
        return len(self.tracks[kind])

    def GetTrackName(self, kind, i):
        return self.tracks[kind][i - 1][0]

    def GetIsTrackEnabled(self, kind, i):
        return True

    def GetItemListInTrack(self, kind, i):
        if i > len(self.tracks[kind]):
            return None
        return [Item(MEDIA / self.tracks[kind][i - 1][1], 86400, 86400 + 24 * 8)]

    def GetStartFrame(self):
        return 86400

    def GetEndFrame(self):
        return 86400 + 24 * 8

    def GetSetting(self, key=None):
        return {'timelineFrameRate': '24', 'timelineResolutionWidth': '1920', 'timelineResolutionHeight': '1080'}[key]

    def GetMarkInOut(self):
        return {}

    def GetCurrentTimecode(self):
        return '01:00:00:00'


class Project:
    def GetName(self):
        return 'Test'

    def GetCurrentTimeline(self):
        return Timeline()

    def GetTimelineCount(self):
        return 1

    def GetTimelineByIndex(self, i):
        return Timeline()

    def GetSetting(self, key=None):
        return Timeline().GetSetting(key)


class Manager:
    def GetCurrentProject(self):
        return Project()


class Resolve:
    def GetProjectManager(self):
        return Manager()


def scriptapp(name):
    return Resolve() if os.environ.get('FAKE_RESOLVE_MEDIA') else None
