"""Base data provider interface."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
import pandas as pd


class DataProvider(ABC):
    @abstractmethod
    def get_ohlcv(self, symbol: str, period: str = "1y", interval: str = "1d") -> pd.DataFrame:
        ...

    @abstractmethod
    def get_index(self, name: str) -> Dict[str, Any]:
        ...

    @abstractmethod
    def get_vix(self) -> float:
        ...
