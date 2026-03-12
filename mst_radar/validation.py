import os
import struct


def validate_r4_file(filepath, filename=None):
    """Validate that a file is a legitimate .r4 radar data file.

    Returns (is_valid, error_message). error_message is None if valid.
    """
    # Extension check (use original filename if provided, else filepath)
    name = filename or os.path.basename(filepath)
    if not name.lower().endswith('.r4'):
        return False, f"Expected .r4 file, got '{os.path.splitext(name)[1] or 'no extension'}'"

    # File must exist and be readable
    if not os.path.isfile(filepath):
        return False, "File not found"

    file_size = os.path.getsize(filepath)

    # Minimum size: one 128-byte header
    if file_size < 128:
        return False, f"File too small ({file_size} bytes), minimum is 128 bytes for a header"

    # Parse the first 128-byte header
    try:
        with open(filepath, 'rb') as f:
            header_data = f.read(128)
    except IOError as e:
        return False, f"Cannot read file: {e}"

    if len(header_data) < 128:
        return False, "File too small to contain a valid header"

    try:
        radar_type = struct.unpack('<h', header_data[0:2])[0]
        nrgb = struct.unpack('<h', header_data[4:6])[0]
        nfft = struct.unpack('<h', header_data[6:8])[0]
        nicoh = struct.unpack('<h', header_data[10:12])[0]
        nbeams = struct.unpack('<h', header_data[40:42])[0]
    except struct.error:
        return False, "Cannot parse header — file is not a valid .r4 format"

    # Radar type must be 1 (30 MHz) or 2 (53 MHz)
    if radar_type not in (1, 2):
        return False, f"Invalid radar type {radar_type} (expected 1 or 2)"

    # Range bins sanity
    if nrgb <= 0 or nrgb > 10000:
        return False, f"Invalid number of range bins: {nrgb}"

    # FFT points must be a power of 2
    if nfft <= 0 or (nfft & (nfft - 1)) != 0:
        return False, f"Invalid FFT size {nfft} (must be a power of 2)"

    # Incoherent integrations
    if nicoh <= 0:
        return False, f"Invalid number of incoherent integrations: {nicoh}"

    # DBS mode expects 5 beams
    if nbeams != 5:
        return False, f"Expected 5 beams (DBS mode), got {nbeams}"

    # File size consistency: should be a multiple of block_size
    data_size = nfft * nrgb * 8
    block_size = 128 + data_size
    n_blocks = file_size // block_size
    remainder = file_size % block_size

    if n_blocks == 0:
        return False, f"File too small for even one data block (need {block_size} bytes, got {file_size})"

    if remainder != 0:
        return False, (
            f"File size {file_size} is not a multiple of block size {block_size} "
            f"({n_blocks} complete blocks, {remainder} bytes leftover)"
        )

    return True, None
