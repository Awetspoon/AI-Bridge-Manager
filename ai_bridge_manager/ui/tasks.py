"""Run connection checks off the Tk thread, then deliver results on it."""
import queue
import threading


def background(window, operation, completed):
    results = queue.Queue()
    def work():
        try:
            results.put((operation(), None))
        except Exception as exc:
            results.put((None, str(exc)))
    threading.Thread(target=work, daemon=True).start()
    def poll():
        if not window.winfo_exists():
            return
        try:
            value, error = results.get_nowait()
        except queue.Empty:
            window.after(100, poll)
            return
        completed(value, error)
    window.after(100, poll)
