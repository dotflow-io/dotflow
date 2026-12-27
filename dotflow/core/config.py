"""Config module"""

from __future__ import annotations

from dotflow.abc.log import Log
from dotflow.abc.metrics import Metrics
from dotflow.abc.notify import Notify
from dotflow.abc.scheduler import Scheduler
from dotflow.abc.server import Server
from dotflow.abc.storage import Storage
from dotflow.abc.tracer import Tracer
from dotflow.core.concurrency import validate_limit
from dotflow.core.exception import NotCallableObject
from dotflow.core.start_method import resolve_context
from dotflow.providers.log_default import LogDefault
from dotflow.providers.metrics_default import MetricsDefault
from dotflow.providers.notify_default import NotifyDefault
from dotflow.providers.scheduler_default import SchedulerDefault
from dotflow.providers.server_default import ServerDefault
from dotflow.providers.storage_default import StorageDefault
from dotflow.providers.tracer_default import TracerDefault


class Config:
    """
    Import:
        You can import the **Config** class with:

            from dotflow import Config

            from dotflow.providers import (
                StorageDefault,
                NotifyDefault,
                LogDefault,
                SchedulerDefault,
            )

    Example:
        `class` dotflow.core.config.Config

            config = Config(
                storage=StorageFile(path=".output"),
                notify=NotifyDefault(),
                log=LogDefault()
            )

    Args:
        storage (Optional[Storage]): Type of the storage.
        notify (Optional[Notify]): Type of the notify.
        log (Optional[Log]): Type of the log.
        scheduler (Optional[Scheduler]): Type of the scheduler.
        tracer (Optional[Tracer]): Type of the tracer.
        metrics (Optional[Metrics]): Type of the metrics.
        max_concurrency (Optional[int]): Maximum number of worker processes
            in parallel mode. Defaults to the number of CPUs.
        mp_context (Optional[str]): How worker processes start: **spawn**,
            **fork** or **forkserver**. Defaults to the environment variable
            DOTFLOW_MP_CONTEXT, then to **spawn**.

    Attributes:
        storage (Optional[Storage]):
        notify (Optional[Notify]):
        log (Optional[Log]):
        scheduler (Optional[Scheduler]):
        tracer (Optional[Tracer]):
        metrics (Optional[Metrics]):
        max_concurrency (Optional[int]):
        mp_context (Optional[str]):
    """

    _PROVIDERS = {
        "storage": Storage,
        "notify": Notify,
        "log": Log,
        "server": Server,
        "scheduler": Scheduler,
        "tracer": Tracer,
        "metrics": Metrics,
    }

    def __init__(
        self,
        storage: Storage | None = None,
        notify: Notify | None = None,
        log: Log | None = None,
        server: Server | None = None,
        scheduler: Scheduler | None = None,
        tracer: Tracer | None = None,
        metrics: Metrics | None = None,
        max_concurrency: int | None = None,
        mp_context: str | None = None,
    ) -> None:
        self.storage = storage if storage is not None else StorageDefault()
        self.notify = notify if notify is not None else NotifyDefault()
        self.log = log if log is not None else LogDefault()
        self.server = server if server is not None else ServerDefault()
        self.scheduler = (
            scheduler if scheduler is not None else SchedulerDefault()
        )
        self.tracer = tracer if tracer is not None else TracerDefault()
        self.metrics = metrics if metrics is not None else MetricsDefault()
        self.max_concurrency = validate_limit(
            name="max_concurrency", value=max_concurrency
        )
        self.mp_context = mp_context

        self._validate()

    def _validate(self) -> None:
        if self.mp_context is not None:
            resolve_context(self.mp_context)

        for name, abc in self._PROVIDERS.items():
            value = getattr(self, name)
            if value is not None and not isinstance(value, abc):
                raise NotCallableObject(name=name)
