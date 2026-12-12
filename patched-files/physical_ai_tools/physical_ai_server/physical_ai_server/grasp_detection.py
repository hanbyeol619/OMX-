"""Reference-image validation for the OMX wrist camera grasp region."""

import os
import tempfile
from pathlib import Path

import cv2
import numpy as np


REFERENCE_SIZE = (64, 64)       # grayscale thumbnail compared against the references
MAX_REFERENCE_ANGLE_GAP = .14   # rad; empty and held references must share a gripper angle
MIN_REFERENCE_DISTANCE = .055   # the two references must differ by at least this much
ANGLE_TOLERANCE = .10           # rad from the held reference angle for a grasp
DISTINCT_ANGLE_TOLERANCE = .16  # wider tolerance when the image match is unambiguous


class GraspDetector:
    def __init__(self, file):
        self.file = file
        self.references = {}
        if file.is_file():
            try:
                with np.load(file, allow_pickle=False) as data:
                    for label in ('empty', 'held'):
                        if label not in data:
                            continue
                        image = data[label]
                        angle = float(data[f'{label}_angle'])
                        if image.shape == REFERENCE_SIZE and image.dtype == np.uint8 and np.isfinite(angle):
                            self.references[label] = image, angle
            except (OSError, ValueError, KeyError):
                self.references.clear()

    @staticmethod
    def crop(data):
        try:
            gray = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_GRAYSCALE)
        except cv2.error as error:
            raise ValueError('그리퍼 카메라 영상을 읽을 수 없습니다.') from error
        if gray is None:
            raise ValueError('그리퍼 카메라 영상을 읽을 수 없습니다.')
        height, width = gray.shape
        region = gray[height * 3 // 10:height * 7 // 10, width * 3 // 10:width * 7 // 10]
        return cv2.resize(region, REFERENCE_SIZE, interpolation=cv2.INTER_AREA)

    @staticmethod
    def distance(a, b):
        return float(cv2.absdiff(a, b).mean()) / 255

    def check_references(self):
        if not all(label in self.references for label in ('empty', 'held')):
            raise ValueError('빈 그리퍼와 탁구공을 잡은 카메라 기준을 각각 저장하세요.')
        empty, empty_angle = self.references['empty']
        held, held_angle = self.references['held']
        if abs(empty_angle - held_angle) > MAX_REFERENCE_ANGLE_GAP:
            raise ValueError('두 기준의 그리퍼 각도를 비슷하게 맞춘 뒤 다시 저장하세요.')
        if self.distance(empty, held) < MIN_REFERENCE_DISTANCE:
            raise ValueError('두 기준 영상이 너무 비슷합니다. 공이 카메라 중앙에 보이도록 다시 저장하세요.')

    def capture(self, label, data, angle):
        image = self.crop(data)
        references = self.references | {label: (image, angle)}
        self.file.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=self.file.parent, delete=False) as out:
            temporary = Path(out.name)
            try:
                values = {}
                for key, (reference, position) in references.items():
                    values[key] = reference
                    values[f'{key}_angle'] = position
                np.savez_compressed(out, **values)
                out.flush()
                os.replace(temporary, self.file)
            finally:
                temporary.unlink(missing_ok=True)
        self.references = references

    @staticmethod
    def distinct_match(held, empty):
        return held <= .22 and empty - held >= .20 and held <= .45 * empty

    @classmethod
    def matches_distances(cls, held, empty):
        close_match = held <= .14 and held + .025 < empty and held < .65 * empty
        return close_match or cls.distinct_match(held, empty)

    def classify(self, data, angle):
        held, held_angle = self.references['held']
        image = self.crop(data)
        positive = self.distance(image, held)
        negative = self.distance(image, self.references['empty'][0])
        # Strong visual separation tolerates more pose variation; neither signal alone is enough.
        tolerance = (DISTINCT_ANGLE_TOLERANCE if self.distinct_match(positive, negative)
                     else ANGLE_TOLERANCE)
        angle_error = abs(angle - held_angle)
        matches = angle_error <= tolerance and self.matches_distances(positive, negative)
        detail = (
            f'영상 차이 · 파지 {positive:.3f}, 빈 상태 {negative:.3f} · '
            f'그리퍼 {angle:.3f}, 기준 {held_angle:.3f} rad '
            f'(차이 {angle_error:.3f} / 허용 {tolerance:.3f})'
        )
        retry_candidate = (not matches and angle_error <= ANGLE_TOLERANCE
                           and positive <= .28 and negative - positive >= .10)
        return matches, retry_candidate, detail

    def matches(self, data, angle):
        return self.classify(data, angle)[0]
