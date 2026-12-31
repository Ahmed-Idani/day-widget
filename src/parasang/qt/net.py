"""Work that takes a while, on a thread, one after the other. The answer comes back on the UI's."""
import threading

from PySide6.QtCore import QObject, Signal

from parasang.online.account import AccountError


class Net(QObject):
    _done = Signal(object, object, object)

    def __init__(self, parent):
        super().__init__(parent)
        self.lock = threading.Lock()
        self.closing = False
        self._done.connect(lambda then, answer, wrong: self.closing or then(answer, wrong))

    def run(self, work, then):
        """then(answer, "" or what is wrong), on the UI's thread."""
        def go():
            answer, wrong = None, ""
            with self.lock:
                try:
                    answer = work()
                except AccountError as e:
                    wrong = str(e)
                except Exception:               # an answer that makes no sense
                    wrong = "That did not work. Try again later."
            if not self.closing:
                self._done.emit(then, answer, wrong)
        threading.Thread(target=go, name="net", daemon=True).start()
