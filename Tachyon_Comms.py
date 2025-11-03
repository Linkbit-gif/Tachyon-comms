"""Tachyon communications simulation and schema utilities.

This module models the conceptual components of a hypothetical tachyonic
communication network.  It is intentionally small, but aims to demonstrate
modern Python practices such as structured data handling, robust error
checking and a clean persistence layer.
"""

from __future__ import annotations

import logging
import math
import sqlite3
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Deque, Iterable, Iterator, List, Optional, Tuple

import numpy as np

# ---------------------------------------------------------------------------
# Constants & logging

SPEED_OF_LIGHT = 299_792_458  # Speed of light in m/s
FTL_FACTOR = 1.5  # Tachyon speed is 1.5x faster than light
BUFFER_SIZE = 100  # Maximum size of communication buffer
DEFAULT_DATABASE = Path("tachyon_signals3.db")


logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")


# ---------------------------------------------------------------------------
# Persistence helpers

class SignalRepository:
    """Persistence layer for tachyon signals.

    The repository is intentionally light-weight.  Connections are created on
    demand so that callers do not have to manage connection lifetime.  This
    also makes the class easy to test because an in-memory SQLite database can
    be supplied during unit tests.
    """

    def __init__(self, database_path: Path = DEFAULT_DATABASE) -> None:
        self.database_path = Path(database_path)
        # Ensure the parent directory exists before SQLite tries to create the file.
        if not self.database_path.parent.exists():
            self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._ensure_schema()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.database_path)

    def _ensure_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS signal_data (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT NOT NULL,
                    destination TEXT NOT NULL,
                    azimuth_angle REAL NOT NULL,
                    velocity REAL NOT NULL,
                    time_of_flight REAL NOT NULL,
                    signal_content TEXT NOT NULL,
                    status TEXT NOT NULL,
                    timestamp TEXT NOT NULL
                )
                """
            )

    def insert_signal(self, record: "SignalRecord") -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO signal_data (
                    source,
                    destination,
                    azimuth_angle,
                    velocity,
                    time_of_flight,
                    signal_content,
                    status,
                    timestamp
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.source,
                    record.destination,
                    record.azimuth_angle,
                    record.velocity,
                    record.time_of_flight,
                    record.signal_content,
                    record.status,
                    record.timestamp.isoformat(),
                ),
            )

    def processed_statistics(self) -> Optional[Tuple[int, float, float]]:
        with self._connect() as conn:
            cursor = conn.execute(
                """
                SELECT COUNT(*), AVG(time_of_flight), AVG(velocity)
                FROM signal_data
                WHERE status = 'Processed'
                """
            )
            result = cursor.fetchone()
        if result is None or result[0] == 0:
            return None
        total_signals, avg_time_of_flight, avg_velocity = result
        # SQLite returns floats even for COUNT(*).  Cast for clarity.
        return int(total_signals), float(avg_time_of_flight), float(avg_velocity)


@dataclass(slots=True)
class SignalRecord:
    """Lightweight container used when persisting processed signals."""

    source: str
    destination: str
    azimuth_angle: float
    velocity: float
    time_of_flight: float
    signal_content: str
    status: str
    timestamp: datetime


# ---------------------------------------------------------------------------
# Domain objects


@dataclass(slots=True)
class TachyonSignal:
    """Representation of a signal travelling between two 3D coordinates."""

    source: np.ndarray
    destination: np.ndarray
    azimuth_angle: float
    velocity: float
    content: str
    timestamp: datetime = field(default_factory=datetime.utcnow)

    def __post_init__(self) -> None:
        self.source = np.asarray(self.source, dtype=float)
        self.destination = np.asarray(self.destination, dtype=float)
        if self.source.shape != (3,) or self.destination.shape != (3,):
            raise ValueError("Source and destination must be 3D coordinates")
        if self.velocity <= 0:
            raise ValueError("Signal velocity must be greater than zero")

    def calculate_distance(self) -> float:
        """Calculate Euclidean distance between source and destination."""

        return float(np.linalg.norm(self.destination - self.source))

    def calculate_time_of_flight(self) -> float:
        """Calculate the time required for the signal to reach its destination."""

        return self.calculate_distance() / self.velocity

    def adjust_azimuth(self) -> None:
        """Apply azimuthal correction to the signal orientation.

        The original implementation rotated the absolute destination vector,
        which unintentionally shifted the effective source of the signal.  The
        corrected approach rotates the vector relative to the source so the
        spatial relationship is preserved.
        """

        radians = math.radians(self.azimuth_angle)
        rotation_matrix = np.array(
            [
                [math.cos(radians), -math.sin(radians), 0.0],
                [math.sin(radians), math.cos(radians), 0.0],
                [0.0, 0.0, 1.0],
            ]
        )
        relative_vector = self.destination - self.source
        rotated = rotation_matrix @ relative_vector
        self.destination = self.source + rotated

    def as_record(self, status: str) -> SignalRecord:
        """Convert the signal into a serialisable record."""

        return SignalRecord(
            source=self._format_vector(self.source),
            destination=self._format_vector(self.destination),
            azimuth_angle=self.azimuth_angle,
            velocity=self.velocity,
            time_of_flight=self.calculate_time_of_flight(),
            signal_content=self.content,
            status=status,
            timestamp=self.timestamp,
        )

    @staticmethod
    def _format_vector(vector: np.ndarray) -> str:
        return ",".join(f"{component:.3f}" for component in vector)


class LinguisticsInterpreter:
    """Simple keyword-based linguistic interpreter."""

    EMERGENCY_KEYWORDS = ("emergency", "distress")
    STATUS_KEYWORDS = ("status", "report")

    def interpret(self, content: str) -> str:
        logging.info("Interpreting signal content: %s", content)
        content_lower = content.lower()
        if any(keyword in content_lower for keyword in self.EMERGENCY_KEYWORDS):
            return "Priority Processing: Emergency signal detected."
        if any(keyword in content_lower for keyword in self.STATUS_KEYWORDS):
            return "Acknowledged: Status inquiry received."
        return "Standard Processing: Content logged."


class CommunicationBuffer:
    """FIFO buffer for managing a stream of tachyon signals."""

    def __init__(self, max_size: int) -> None:
        self.buffer: Deque[TachyonSignal] = deque(maxlen=max_size)

    def add_signal(self, signal: TachyonSignal) -> None:
        if len(self.buffer) == self.buffer.maxlen:
            logging.error("Buffer overflow: signal discarded.")
            return
        self.buffer.append(signal)

    def __iter__(self) -> Iterator[TachyonSignal]:
        while self.buffer:
            yield self.buffer.popleft()


class TachyonResistor:
    """Applies a configurable resistance factor to signal velocity."""

    def __init__(self, resistance_level: float = 1.0) -> None:
        if resistance_level <= 0:
            raise ValueError("Resistance level must be greater than zero")
        self.resistance_level = resistance_level

    def regulate_signal(self, signal: TachyonSignal) -> None:
        signal.velocity *= self.resistance_level
        logging.info("Signal velocity regulated to %.2f m/s", signal.velocity)


class DataAnalytics:
    """Thin analytical layer wrapping database statistics."""

    def __init__(self, repository: SignalRepository) -> None:
        self.repository = repository

    def generate_statistics(self) -> None:
        logging.info("Generating statistics...")
        stats = self.repository.processed_statistics()
        if not stats:
            logging.info("No processed signals available for analytics yet.")
            return
        total_signals, avg_time_of_flight, avg_velocity = stats
        logging.info("Total Processed Signals: %d", total_signals)
        logging.info("Average Time of Flight: %.6f seconds", avg_time_of_flight)
        logging.info("Average Velocity: %.2f m/s", avg_velocity)


# ---------------------------------------------------------------------------
# Simulation driver


def tachyon_simulation(
    *,
    buffer_size: int = BUFFER_SIZE,
    repository: Optional[SignalRepository] = None,
) -> None:
    """Run the tachyon communication simulation with example signals."""

    repository = repository or SignalRepository()
    buffer = CommunicationBuffer(buffer_size)
    resistor = TachyonResistor()
    linguistics_interpreter = LinguisticsInterpreter()
    analytics = DataAnalytics(repository)

    signals: List[TachyonSignal] = [
        TachyonSignal(
            source=[0, 0, 0],
            destination=[1000, 2000, 3000],
            azimuth_angle=45,
            velocity=FTL_FACTOR * SPEED_OF_LIGHT,
            content="Emergency: Reactor status critical.",
        ),
        TachyonSignal(
            source=[500, 500, 500],
            destination=[1500, 2500, 3500],
            azimuth_angle=30,
            velocity=FTL_FACTOR * SPEED_OF_LIGHT,
            content="Request: System status update.",
        ),
    ]

    for signal in signals:
        resistor.regulate_signal(signal)
        buffer.add_signal(signal)

    for signal in buffer:
        try:
            signal.adjust_azimuth()
            logging.info("Processing Signal from %s to %s", signal.source, signal.destination)
            response = linguistics_interpreter.interpret(signal.content)
            logging.info("Response: %s", response)
            repository.insert_signal(signal.as_record(status="Processed"))
        except Exception as exc:  # pragma: no cover - defensive logging
            logging.exception("Error processing signal: %s", exc)
            repository.insert_signal(signal.as_record(status="Error"))

    analytics.generate_statistics()


if __name__ == "__main__":
    tachyon_simulation()

