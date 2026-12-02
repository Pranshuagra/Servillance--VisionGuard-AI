
import cv2
import numpy as np
import time
import logging

from datetime import datetime


logger = logging.getLogger(__name__)


class EventDetector:

    def __init__(
        self,
        zones,
        camera_id="CAM_01",
        loitering_seconds=10,
        entry_cooldown=3,
        line_position=0.50,
        line_cooldown=2,
        zone_confirm_frames=3
    ):
        self.camera_id = camera_id
        self.zones = zones
        self.zone_confirm_frames = zone_confirm_frames
        self.loitering_seconds = loitering_seconds
        self.entry_cooldown = entry_cooldown
        self.line_position = line_position
        self.line_cooldown = line_cooldown
        # Store tracking history
        self.track_history = {}

        # Zone colors
        self.colors = [
            (0, 0, 255),
            (255, 0, 255),
            (0, 165, 255),
            (255, 255, 0),
            (255, 0, 0),
            (0, 255, 255)
        ]

        logger.info(
            "Multi-zone event detector initialized: %s zones",
            len(self.zones)
        )

    def create_event(
        self,
        event_type,
        track_id,
        zone_id=None,
        zone_name=None
    ):

        event = {
            "event_type": event_type,
            "camera_id": self.camera_id,
            "track_id": track_id,
            "zone_id": zone_id,
            "zone_name": zone_name,
            "timestamp": datetime.now().strftime(
                "%Y-%m-%d %H:%M:%S"
            )
        }

        logger.warning(
            "EVENT: %s | Zone: %s | Track ID: %s | Time: %s",
            event_type,
            zone_name,
            track_id,
            event["timestamp"]
        )

        return event

    def process(self, frame, result):

        height, width = frame.shape[:2]

        current_time = time.monotonic()

        events = []

        # Zone-wise people count
        zone_counts = {
            zone["id"]: 0
            for zone in self.zones
        }

        # Prepare zone polygons
        polygons = {}

        for index, zone in enumerate(self.zones):

            points = [
                (
                    int(x * width),
                    int(y * height)
                )
                for x, y in zone["points"]
            ]

            polygon = np.array(
                points,
                dtype=np.int32
            )

            polygons[zone["id"]] = polygon

            color = self.colors[
                index % len(self.colors)
            ]

            # Draw polygon
            cv2.polylines(
                frame,
                [polygon],
                True,
                color,
                2
            )

            # Display zone name
            label_x, label_y = points[0]

            cv2.putText(
                frame,
                zone["name"],
                (label_x, max(label_y - 10, 20)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                color,
                2
            )

        # Draw virtual line
        line_x = int(
            self.line_position * width
        )

        cv2.line(
            frame,
            (line_x, int(0.15 * height)),
            (line_x, int(0.95 * height)),
            (255, 0, 0),
            2
        )

        cv2.putText(
            frame,
            "VIRTUAL LINE",
            (line_x + 5, int(0.15 * height) + 25),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (255, 0, 0),
            2
        )

        boxes = result.boxes

        if boxes is not None and boxes.id is not None:

            for index, box in enumerate(boxes):

                track_id = int(
                    boxes.id[index].item()
                )

                class_id = int(
                    box.cls[0].item()
                )

                class_name = result.names[class_id]

                # Only track people
                if class_name != "person":
                    continue

                x1, y1, x2, y2 = map(
                    int,
                    box.xyxy[0].tolist()
                )

                # Person center
                center_x = (x1 + x2) // 2
                center_y = (y1 + y2) // 2

                current_center = (
                    center_x,
                    center_y
                )

                # Initialize tracking history
                if track_id not in self.track_history:

                    self.track_history[track_id] = {
                        "previous_center": None,
                        "last_seen": current_time,
                        "last_line_crossing_time": None,
                        "zones": {}
                    }

                history = self.track_history[track_id]

                history["last_seen"] = current_time

                # Initialize zone-specific history
                for zone in self.zones:

                    zone_id = zone["id"]

                    if zone_id not in history["zones"]:

                        history["zones"][zone_id] = {
                            "inside": False,
                            "entry_time": None,
                            "loitering_triggered": False,
                            "last_entry_event_time": None,
                            "entry_candidate_frames": 0,
                            "exit_candidate_frames": 0
                        }

                # Check every zone independently
                for zone in self.zones:

                    zone_id = zone["id"]

                    zone_name = zone["name"]

                    polygon = polygons[zone_id]

                    zone_history = history["zones"][zone_id]

                    inside_zone = (
                        cv2.pointPolygonTest(
                            polygon,
                            current_center,
                            False
                        ) >= 0
                    )

                    # Zone entry
                    # Zone Entry Debouncing

                    if inside_zone:

                        zone_history["exit_candidate_frames"] = 0

                        if not zone_history["inside"]:

                            zone_history["entry_candidate_frames"] += 1

                            # Confirm entry after consecutive frames
                            if (
                                zone_history["entry_candidate_frames"]
                                >= self.zone_confirm_frames
                            ):

                                last_entry = zone_history["last_entry_event_time"]

                                if (
                                    last_entry is None
                                    or current_time - last_entry >= self.entry_cooldown
                                ):

                                    events.append(
                                        self.create_event(
                                            "RESTRICTED_ZONE_ENTRY",
                                            track_id,
                                            zone_id,
                                            zone_name
                                        )
                                    )

                                    zone_history["last_entry_event_time"] = current_time

                                zone_history["inside"] = True
                                zone_history["entry_time"] = current_time
                                zone_history["loitering_triggered"] = False
                                zone_history["entry_candidate_frames"] = 0

                    else:

                        zone_history["entry_candidate_frames"] = 0

                        if zone_history["inside"]:

                            zone_history["exit_candidate_frames"] += 1

                            # Confirm exit after consecutive frames
                            if (
                                zone_history["exit_candidate_frames"]
                                >= self.zone_confirm_frames
                            ):

                                zone_history["inside"] = False
                                zone_history["entry_time"] = None
                                zone_history["loitering_triggered"] = False
                                zone_history["exit_candidate_frames"] = 0

                    # Confirmed zone occupancy
                    if zone_history["inside"]:

                        zone_counts[zone_id] += 1

                        if zone_history["entry_time"] is None:
                            zone_history["entry_time"] = current_time

                        # Loitering detection
                        if (
                            not zone_history["loitering_triggered"]
                            and current_time - zone_history["entry_time"]
                            >= self.loitering_seconds
                        ):

                            events.append(
                                self.create_event(
                                    "LOITERING_DETECTED",
                                    track_id,
                                    zone_id,
                                    zone_name
                                )
                            )

                            zone_history["loitering_triggered"] = True
                    
                # Line crossing detection

                # Line Crossing Detection
                previous_center = history["previous_center"]

                if previous_center is not None:

                    previous_x = previous_center[0]
                    previous_y = previous_center[1]

                    previous_side = previous_x - line_x
                    current_side = center_x - line_x

                    crossed_line = (
                        (previous_side < 0 and current_side >= 0)
                        or
                        (previous_side > 0 and current_side <= 0)
                    )

                    last_crossing = history["last_line_crossing_time"]

                    if crossed_line and (
                        last_crossing is None
                        or current_time - last_crossing >= self.line_cooldown
                    ):

                        # Identify the zone associated with the crossing.
                        crossing_zone_id = None
                        crossing_zone_name = "Virtual Line"

                        # First check the person's current position.
                        for zone in self.zones:
                            polygon = polygons[zone["id"]]

                            if cv2.pointPolygonTest(
                                polygon,
                                current_center,
                                False
                            ) >= 0:

                                crossing_zone_id = zone["id"]
                                crossing_zone_name = zone["name"]
                                break

                        # If current position is outside all zones,
                        # check the previous position.
                        if crossing_zone_id is None:

                            for zone in self.zones:
                                polygon = polygons[zone["id"]]

                                if cv2.pointPolygonTest(
                                    polygon,
                                    previous_center,
                                    False
                                ) >= 0:

                                    crossing_zone_id = zone["id"]
                                    crossing_zone_name = zone["name"]
                                    break

                        events.append(
                            self.create_event(
                                "LINE_CROSSING",
                                track_id,
                                crossing_zone_id,
                                crossing_zone_name
                            )
                        )

                        history["last_line_crossing_time"] = current_time

                # Always update previous center exactly once.
                history["previous_center"] = current_center

                  
                # Draw center point
                cv2.circle(
                    frame,
                    current_center,
                    5,
                    (255, 255, 0),
                    -1
                )

        # Remove stale tracking history
        stale_ids = [
            track_id
            for track_id, history in self.track_history.items()
            if current_time - history["last_seen"] > 30
        ]

        for track_id in stale_ids:

            del self.track_history[track_id]

        # Return total zone occupancy
        total_zone_count = sum(
            zone_counts.values()
        )

        return frame, events, total_zone_count
