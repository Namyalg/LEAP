"""Arduino serial command format, shared by the debug and real controllers.

From LEAP_sprayer spray_serialctrl/serialcontroller.py (validate_cmd), moved to its own
module so it needs neither pyserial nor typing.assert_never (Python 3.11+).
"""


def validate_cmd(cmd: str) -> bool:
    """
    Validates the given command, assuming 4 total nozzles on the center boom of the sprayer

    May throw a NotImplementedException if asked to work with a command we haven't fully defined.
    This should not be caught, because this is a serious programmer logic error.
    """
    # super important to newline terminate for serial controller
    if len(cmd) > 0 and cmd[-1] != '\n':
        return False

    try:
        match cmd[0]:
            case 'N':
                match cmd[1]:
                    case 'X':
                        return len(cmd) == len('NX\n')  # no acceptable args
                    case 'S':
                        match cmd[2]:
                            case 'C':
                                nozzle_num = int(cmd[3])
                                if not 0 <= nozzle_num <= 3:
                                    return False

                                if cmd[5] == '\n':  # backward compatibility with older format
                                    nozzle_state = int(cmd[4])
                                    return 0 <= nozzle_state <= 1

                                else:
                                    if cmd[6] != '\n':
                                        return False

                                    nozzle_state = int(''.join(cmd[4:6]))
                                    return 0 <= nozzle_state <= 50
                            case 'L':
                                raise NotImplementedError('Left boom not yet supported')
                            case 'R':
                                raise NotImplementedError('Right boom not yet supported')
                            case _:
                                return False
                    case 'B':  # broadcast sprayer, not implemented
                        raise NotImplementedError('Broadcast sprayer is not yet supported')
                    case _:
                        return False
            case 'P':
                status = int(cmd[1])
                if status == 0 or status == 1:
                    return len(cmd) == len('P0\n')
                else:
                    return False
            case _:
                return False
    # allows for safely indexing/extracting without having to put checks everywhere
    except (IndexError, ValueError):
        return False

    raise AssertionError('unreachable')  # upstream: typing.assert_never (Python 3.11+)
