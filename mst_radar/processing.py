import os
import struct

import numpy as np

from mst_radar.constants import C, RADAR_FREQ, BEAM_IDS, BEAM_ORDER, BEAM_ID_TO_NAME


# --------------- Header Parsing ---------------

def parse_header(filename, offset=0):
    """Parse a 128-byte header at the given file offset."""
    with open(filename, 'rb') as f:
        f.seek(offset)
        header_data = f.read(128)

    radar_type = struct.unpack('<h', header_data[0:2])[0]
    baud_length = struct.unpack('<h', header_data[2:4])[0]
    nrgb = struct.unpack('<h', header_data[4:6])[0]
    nfft = struct.unpack('<h', header_data[6:8])[0]
    ncoh = struct.unpack('<h', header_data[8:10])[0]
    nicoh = struct.unpack('<h', header_data[10:12])[0]
    ipp = struct.unpack('<h', header_data[12:14])[0]
    pwd = struct.unpack('<h', header_data[14:16])[0]
    cflg = struct.unpack('<h', header_data[16:18])[0]
    w1start = struct.unpack('<h', header_data[20:22])[0]
    nbeams = struct.unpack('<h', header_data[40:42])[0]
    beam = struct.unpack('<h', header_data[42:44])[0]
    scan_cycle = struct.unpack('<h', header_data[44:46])[0]

    return {
        'radar_type': radar_type, 'baud_length': baud_length,
        'nrgb': nrgb, 'nfft': nfft, 'ncoh': ncoh, 'nicoh': nicoh,
        'ipp': ipp, 'pwd': pwd, 'cflg': cflg, 'w1start': w1start,
        'nbeams': nbeams, 'beam': beam, 'scan_cycle': scan_cycle,
    }


# --------------- Block-Aware File Scanning ---------------

def read_block_headers(filename):
    """Scan entire .r4 file and parse the 128-byte header at each block boundary."""
    file_size = os.path.getsize(filename)
    base_header = parse_header(filename, offset=0)
    nfft = base_header['nfft']
    nrgb = base_header['nrgb']
    data_size = nfft * nrgb * 8
    block_size = 128 + data_size
    n_blocks = file_size // block_size

    blocks = []
    for i in range(n_blocks):
        offset = i * block_size
        hdr = parse_header(filename, offset=offset)
        beam_name = BEAM_ID_TO_NAME.get(hdr['beam'], f'unknown({hdr["beam"]})')
        blocks.append({
            'block_index': i, 'offset': offset, 'beam_id': hdr['beam'],
            'beam_name': beam_name, 'scan_cycle': hdr['scan_cycle'],
        })

    return blocks, base_header, block_size


def read_radar_beam(filename, beam_direction='zenith', scan_cycle=1):
    """Read one beam's data (nicoh blocks) for a given scan cycle."""
    blocks, header, block_size = read_block_headers(filename)
    nrgb = header['nrgb']
    nfft = header['nfft']
    nicoh = header['nicoh']
    target_beam_id = BEAM_IDS[beam_direction]

    matching = [b for b in blocks
                if b['beam_id'] == target_beam_id and b['scan_cycle'] == scan_cycle]

    if len(matching) < nicoh:
        raise ValueError(
            f"Expected {nicoh} blocks for beam '{beam_direction}' scan {scan_cycle}, "
            f"found {len(matching)}")

    beam_data = np.zeros((nicoh, nfft, nrgb), dtype=np.complex128)

    with open(filename, 'rb') as f:
        for group_idx, block in enumerate(matching[:nicoh]):
            data_offset = block['offset'] + 128
            f.seek(data_offset)
            raw = f.read(nfft * nrgb * 8)
            samples = np.frombuffer(raw, dtype=np.int32)
            samples = samples.reshape(nfft, 2 * nrgb)
            i_data = samples[:, :nrgb].astype(np.float64)
            q_data = samples[:, nrgb:].astype(np.float64)
            beam_data[group_idx] = i_data + 1j * q_data

    return beam_data, header


# --------------- Spectral Processing ---------------

def perform_fft(beam_data, header):
    """FFT each nicoh group independently, compute power, then average (incoherent averaging)."""
    nfft = header['nfft']
    nicoh = beam_data.shape[0]
    power_sum = np.zeros((nfft, header['nrgb']), dtype=np.float64)

    for k in range(nicoh):
        fft_result = np.fft.fft(beam_data[k], n=nfft, axis=0)
        fft_result = np.fft.fftshift(fft_result, axes=0)
        power_sum += np.abs(fft_result) ** 2

    return power_sum / nicoh


def remove_dc_clutter(spectrum, n_bins=3):
    """Replace zero-Doppler bins with interpolated values."""
    nfft = spectrum.shape[0]
    center = nfft // 2
    half = n_bins // 2
    lo = max(center - half - 1, 0)
    hi = min(center + half + 1, nfft - 1)

    for rbin in range(spectrum.shape[1]):
        spectrum[center - half:center + half + 1, rbin] = (
            spectrum[lo, rbin] + spectrum[hi, rbin]) / 2.0
    return spectrum


def estimate_noise_hildebrand_sekhon(spectrum_1d, navg):
    """Hildebrand-Sekhon noise level estimation for one range bin."""
    N = len(spectrum_1d)
    sorted_spec = np.sort(spectrum_1d)
    running_sum = 0.0
    running_sum_sq = 0.0

    for n in range(N):
        running_sum += sorted_spec[n]
        running_sum_sq += sorted_spec[n] ** 2
        mean_n = running_sum / (n + 1)
        var_n = running_sum_sq / (n + 1) - mean_n ** 2
        if var_n > 0:
            R = (mean_n ** 2) / (var_n * navg)
            if R > 1.0:
                if n == 0:
                    return sorted_spec[0]
                return (running_sum - sorted_spec[n]) / n

    return running_sum / N


def compute_spectral_moments(spectrum, velocity_axis, navg):
    """Compute spectral moments (M0, M1, M2) per range bin after noise subtraction."""
    nfft, nrgb = spectrum.shape
    snr_db = np.full(nrgb, np.nan)
    radial_velocity = np.full(nrgb, np.nan)
    spectral_width = np.full(nrgb, np.nan)
    noise_level = np.full(nrgb, np.nan)

    for rbin in range(nrgb):
        spec = spectrum[:, rbin].copy()
        noise = estimate_noise_hildebrand_sekhon(spec, navg)
        noise_level[rbin] = noise
        signal = np.maximum(spec - noise, 0.0)

        peak_idx = np.argmax(signal)
        if signal[peak_idx] <= 0:
            continue

        lo = peak_idx
        while lo > 0 and signal[lo - 1] > 0:
            lo -= 1
        hi = peak_idx
        while hi < nfft - 1 and signal[hi + 1] > 0:
            hi += 1

        sig_region = signal[lo:hi + 1]
        vel_region = velocity_axis[lo:hi + 1]

        M0 = np.sum(sig_region)
        if M0 <= 0:
            continue

        snr_db[rbin] = 10.0 * np.log10(M0 / (nfft * noise)) if noise > 0 else np.nan
        M1 = np.sum(vel_region * sig_region) / M0
        radial_velocity[rbin] = M1
        M2 = np.sqrt(np.sum((vel_region - M1) ** 2 * sig_region) / M0)
        spectral_width[rbin] = M2

    return {
        'snr_db': snr_db, 'radial_velocity': radial_velocity,
        'spectral_width': spectral_width, 'noise_level': noise_level,
    }


# --------------- Axes Computation ---------------

def compute_axes(header):
    """Compute Doppler velocity and range axes from header parameters."""
    freq = RADAR_FREQ.get(header['radar_type'], 30e6)
    wavelength = C / freq
    ipp_s = header['ipp'] * 1e-6
    t_sample = header['ncoh'] * ipp_s
    v_max = wavelength / (4 * t_sample)

    if header.get('cflg', 0) == 1 and header.get('baud_length', 0) > 0:
        range_res = (header['baud_length'] * 1e-6 * C) / 2
    else:
        range_res = (header['pwd'] * 1e-6 * C) / 2

    nfft = header['nfft']
    velocity = np.linspace(-v_max, v_max, nfft, endpoint=False)
    w1start = header['w1start']
    range_km = (w1start + np.arange(header['nrgb'])) * range_res / 1000

    return velocity, range_km, {
        'wavelength': wavelength, 'prf_eff': 1.0 / t_sample,
        'v_max': v_max, 'range_res': range_res,
    }


# --------------- Wind Retrieval ---------------

def compute_uvw(beam_moments, theta_deg=10.0):
    """Compute U, V, W wind components using DBS formulas."""
    theta = np.radians(theta_deg)
    sin_theta = np.sin(theta)

    V_east = beam_moments['east']['radial_velocity']
    V_west = beam_moments['west']['radial_velocity']
    V_north = beam_moments['north']['radial_velocity']
    V_south = beam_moments['south']['radial_velocity']
    V_zenith = beam_moments['zenith']['radial_velocity']

    U = -(V_east - V_west) / (2 * sin_theta)
    V = -(V_north - V_south) / (2 * sin_theta)
    W = V_zenith
    wind_speed = np.sqrt(U ** 2 + V ** 2)

    return {'U': U, 'V': V, 'W': W, 'wind_speed': wind_speed}


def apply_snr_filter(winds, beam_moments, threshold_db=-10.0):
    """Mask wind values where any beam's SNR is below threshold."""
    nrgb = len(winds['U'])
    mask = np.ones(nrgb, dtype=bool)

    for direction in BEAM_ORDER:
        snr = beam_moments[direction]['snr_db']
        mask &= ~np.isnan(snr) & (snr >= threshold_db)

    for key in ['U', 'V', 'W', 'wind_speed']:
        winds[key][~mask] = np.nan

    return winds


def process_scan_cycle(filename, scan_cycle=1, theta_deg=10.0, snr_threshold_db=-10.0):
    """Process all 5 beams for one scan cycle and compute UVW winds."""
    header = parse_header(filename)
    velocity, height_km, physics = compute_axes(header)

    beam_moments = {}
    for direction in BEAM_ORDER:
        try:
            beam_data, _ = read_radar_beam(filename, beam_direction=direction,
                                           scan_cycle=scan_cycle)
        except ValueError as e:
            print(f"  Warning: {e}")
            continue

        power = perform_fft(beam_data, header)
        power = remove_dc_clutter(power, n_bins=3)
        moments = compute_spectral_moments(power, velocity, header['nicoh'])
        beam_moments[direction] = moments

    if len(beam_moments) < 5:
        missing = set(BEAM_ORDER) - set(beam_moments.keys())
        print(f"  Warning: missing beams {missing} for scan {scan_cycle}")

    winds = compute_uvw(beam_moments, theta_deg=theta_deg)
    winds = apply_snr_filter(winds, beam_moments, threshold_db=snr_threshold_db)

    return winds, height_km, beam_moments, header
