class BackendError(RuntimeError):
    pass


class RateLimitError(BackendError):
    pass


class ServerError(BackendError):
    pass


class TimeoutError(BackendError):
    pass


class Backend:
    def complete(self, prompt, settings):
        raise NotImplementedError
