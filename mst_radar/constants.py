C = 3e8  # speed of light (m/s)
RADAR_FREQ = {1: 30e6, 2: 53e6}  # radar type → frequency (Hz)

BEAM_IDS = {'east': 6842, 'west': 7022, 'zenith': 1, 'north': 6932, 'south': 7112}
BEAM_ORDER = ['east', 'west', 'zenith', 'north', 'south']  # order in file
BEAM_ID_TO_NAME = {v: k for k, v in BEAM_IDS.items()}
