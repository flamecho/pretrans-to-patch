raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from .filecoder import FileCoder

class RouteCommand:
    TERMINATOR = bytes([1, 0])

    def __init__(self, _id, args):
        self._id = _id
        self.args = args

    @staticmethod
    def create(coder):
        _id = coder.read_u1()
        args_len = coder.read_u1()
        _args = [coder.read_u4() for _ in range(args_len)]
        coder.verify(RouteCommand.TERMINATOR)
        return RouteCommand(_id, _args)

    def write(self, coder):
        coder.write_u1(self._id)
        coder.write_u1(len(self.args))
        for arg in self.args:
            coder.write_u4(arg)
        coder.write(RouteCommand.TERMINATOR)
