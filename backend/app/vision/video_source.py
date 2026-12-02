
import cv2
import time
import logging

logger = logging.getLogger(__name__)


class VideoSource:

    def __init__(self, source, reconnect_delay=2):
        self.source = source
        self.reconnect_delay = reconnect_delay
        self.cap = None

    def connect(self):

        self.release()

        logger.info("Connecting to camera...")

        if isinstance(self.source, int):
            self.cap = cv2.VideoCapture(self.source)
        else:
            self.cap = cv2.VideoCapture(
                self.source,
                cv2.CAP_FFMPEG
            )

        if not self.cap.isOpened():
            logger.error("Camera connection failed")
            self.release()
            return False

        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        logger.info("Camera connected successfully")

        return True

    def read(self):

        if self.cap is None or not self.cap.isOpened():

            if not self.connect():
                time.sleep(self.reconnect_delay)
                return None

        success, frame = self.cap.read()

        if not success:
            logger.warning("Frame reading failed")
            self.release()
            time.sleep(self.reconnect_delay)
            return None

        return frame

    def release(self):

        if self.cap is not None:
            self.cap.release()
            self.cap = None

        logger.info("Camera released")

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.release()
