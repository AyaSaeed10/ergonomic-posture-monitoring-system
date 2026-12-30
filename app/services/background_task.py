"""
Background task - runs one slow function (e.g. a Firebase request) in a QThread,
so the window never freezes, and reports the result.

    task = BackgroundTask(lambda: save_user_settings(uid, token, settings), ERRORS)
    task.succeeded.connect(...)   # the function's return value
    task.failed.connect(...)      # a friendly message for the user
    task.start()

errors: extra Firebase error codes -> friendly messages for this screen
        (added to COMMON_ERRORS), e.g. {"WEAK_PASSWORD": "..."}.
"""

from PyQt5.QtCore import QThread, pyqtSignal

NO_INTERNET = "No internet connection. Please check your network."
COMMON_ERRORS = {   # errors any screen can get
    "PERMISSION_DENIED": "The database refused the request (permission denied).",
}


class BackgroundTask(QThread):
    succeeded = pyqtSignal(object)
    failed = pyqtSignal(str)
    running = set()                   # the tasks that are not finished yet (see start)

    def __init__(self, task, errors=None):
        super().__init__()
        self.task = task              # a function with no arguments
        self.errors = {**COMMON_ERRORS, **(errors or {})}
        self.finished.connect(self._on_finished)

    def start(self):
        """Remember the task until it is finished: a screen may forget it earlier (when it
        starts a new one), and the app crashes if a running thread is deleted."""
        self.running.add(self)
        super().start()

    def _on_finished(self):
        self.running.discard(self)

    def run(self):
        try:
            self.succeeded.emit(self.task())
        except Exception as error:
            code = str(error).split(" ")[0]
            if "ConnectionError" in type(error).__name__ or "Max retries" in str(error):
                self.failed.emit(NO_INTERNET)
            else:
                self.failed.emit(self.errors.get(code, f"Something went wrong: {error}"))
