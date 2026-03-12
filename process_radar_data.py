"""CLI script for MST Radar L2 Wind Retrieval.

All processing functions are in the mst_radar package.
This script adds matplotlib plotting and ASCII output for standalone use.
"""

import numpy as np
import matplotlib.pyplot as plt

# Re-export from package so existing imports (e.g. from app.py) continue to work
from mst_radar.constants import *  # noqa: F401,F403
from mst_radar.processing import *  # noqa: F401,F403


# --------------- Output & Visualization ---------------

def plot_wind_profiles(winds, height_km, scan_cycle, save_path='wind_profiles.png'):
    """4-panel plot: U, V, W, wind_speed vs height."""
    fig, axes = plt.subplots(1, 4, figsize=(16, 8), sharey=True)

    panels = [
        ('U', 'Zonal Wind U (m/s)', 'tab:blue'),
        ('V', 'Meridional Wind V (m/s)', 'tab:orange'),
        ('W', 'Vertical Wind W (m/s)', 'tab:green'),
        ('wind_speed', 'Wind Speed (m/s)', 'tab:red'),
    ]

    for ax, (key, label, color) in zip(axes, panels):
        valid = ~np.isnan(winds[key])
        ax.plot(winds[key][valid], height_km[valid], '-o', color=color,
                markersize=2, linewidth=0.8)
        ax.set_xlabel(label)
        ax.grid(True, alpha=0.3)
        ax.axvline(0, color='gray', linewidth=0.5, linestyle='--')

    axes[0].set_ylabel('Height (km)')
    fig.suptitle(f'MST Radar Wind Profiles — Scan Cycle {scan_cycle}', fontsize=14)
    plt.tight_layout()
    plt.savefig(save_path, dpi=150)
    plt.show()
    print(f"Wind profiles saved to {save_path}")


def plot_power_spectrum(power_db, velocity, range_km, beam_name='Zenith',
                        save_path='power_spectrum.png'):
    """Plot Doppler power spectrum for selected range bins."""
    n_lines = 5
    indices = np.linspace(0, len(range_km) - 1, n_lines, dtype=int)

    plt.figure(figsize=(12, 8))
    for idx in indices:
        plt.plot(velocity, power_db[:, idx], label=f'{range_km[idx]:.1f} km')

    plt.xlabel('Doppler Velocity (m/s)')
    plt.ylabel('Power (dB)')
    plt.title(f'Doppler Power Spectrum — {beam_name} Beam')
    plt.legend(title='Height')
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(save_path, dpi=150)
    plt.show()
    print(f"Power spectrum saved to {save_path}")


def write_uvw_ascii(filename, winds, height_km, header, scan_cycle):
    """Write UVW wind data in reference ASCII format."""
    with open(filename, 'w') as f:
        f.write("*****HEADER*****\n")
        f.write(f"Scan cycle: {scan_cycle}\n")
        f.write(f"Range bins: {header['nrgb']}\n")
        f.write(f"FFT points: {header['nfft']}\n")
        f.write(f"Coherent integrations: {header['ncoh']}\n")
        f.write(f"Incoherent integrations: {header['nicoh']}\n")
        f.write(f"IPP: {header['ipp']} us\n")
        f.write(f"Pulse width: {header['pwd']} us\n")
        f.write(f"Number of beams: {header['nbeams']}\n")
        f.write(f"Data Type: UVW\n")
        f.write("*****DATA*****\n")
        f.write(f"{'Height':>8s}  {'U':>12s}  {'V':>12s}  {'W':>12s}\n")

        for i in range(len(height_km)):
            u = winds['U'][i]
            v = winds['V'][i]
            w = winds['W'][i]
            if np.isnan(u) or np.isnan(v) or np.isnan(w):
                continue
            f.write(f"{height_km[i]:8.2f}  {u:12.5f}  {v:12.5f}  {w:12.5f}\n")

    print(f"UVW data saved to {filename}")


# ======================= Main =======================
if __name__ == '__main__':
    filename = '3AU2022SHT1.r4'

    # --- File structure analysis ---
    print("=" * 60)
    print("MST Radar L2 Wind Retrieval")
    print("=" * 60)

    blocks, header, block_size = read_block_headers(filename)
    velocity, height_km, physics = compute_axes(header)

    print(f"\nFile structure:")
    print(f"  Total blocks:            {len(blocks)}")
    print(f"  Block size:              {block_size} bytes (128 header + {block_size - 128} data)")

    scan_cycles = sorted(set(b['scan_cycle'] for b in blocks))
    print(f"  Scan cycles found:       {scan_cycles}")

    print(f"\nRadar parameters:")
    print(f"  Radar type:              {header['radar_type']} ({RADAR_FREQ.get(header['radar_type'], 0)/1e6:.0f} MHz)")
    print(f"  Range bins (nrgb):       {header['nrgb']}")
    print(f"  FFT points (nfft):       {header['nfft']}")
    print(f"  Coherent integrations:   {header['ncoh']}")
    print(f"  Incoherent integrations: {header['nicoh']}")
    print(f"  IPP:                     {header['ipp']} us")
    print(f"  Pulse width:             {header['pwd']} us")
    print(f"  Coded pulse (cflg):      {header['cflg']}")
    print(f"  Baud length:             {header['baud_length']} us")
    print(f"  Number of beams:         {header['nbeams']}")
    print(f"  Window offset:           {header['w1start']} bins")

    print(f"\nDerived physics:")
    print(f"  Wavelength:              {physics['wavelength']:.2f} m")
    print(f"  Effective PRF:           {physics['prf_eff']:.2f} Hz")
    print(f"  Range resolution:        {physics['range_res']:.0f} m ({physics['range_res']/1000:.3f} km)")
    print(f"  Max Doppler velocity:    +/-{physics['v_max']:.2f} m/s")
    print(f"  Height coverage:         {height_km[0]:.2f} - {height_km[-1]:.2f} km")

    # --- Block header summary ---
    print(f"\nBlock layout (first 20 blocks):")
    for b in blocks[:20]:
        print(f"  Block {b['block_index']:3d}: beam={b['beam_name']:8s} (id={b['beam_id']:5d}), scan={b['scan_cycle']}")

    # --- Zenith power spectrum (for verification) ---
    print("\n" + "-" * 60)
    print("Processing zenith beam (scan 1) for power spectrum...")
    beam_data, _ = read_radar_beam(filename, beam_direction='zenith', scan_cycle=1)
    power = perform_fft(beam_data, header)
    power_clean = remove_dc_clutter(power.copy(), n_bins=3)
    power_db = 10 * np.log10(power_clean + 1e-10)

    print(f"  Beam data shape: {beam_data.shape}")
    print(f"  Power spectrum shape: {power_db.shape}")

    peak_idx = np.unravel_index(np.argmax(power_db), power_db.shape)
    print(f"  Peak power: {power_db.max():.2f} dB at velocity={velocity[peak_idx[0]]:.2f} m/s, height={height_km[peak_idx[1]]:.2f} km")

    plot_power_spectrum(power_db, velocity, height_km, beam_name='Zenith',
                        save_path='power_spectrum.png')

    # --- L2 Wind Retrieval ---
    print("\n" + "=" * 60)
    print("L2 Wind Retrieval")
    print("=" * 60)

    complete_scans = []
    for sc in scan_cycles:
        beams_in_scan = set(b['beam_name'] for b in blocks if b['scan_cycle'] == sc)
        if set(BEAM_ORDER).issubset(beams_in_scan):
            complete_scans.append(sc)
    print(f"Complete scan cycles: {complete_scans}")

    for sc in complete_scans:
        print(f"\n--- Scan cycle {sc} ---")
        winds, h_km, beam_moments, hdr = process_scan_cycle(
            filename, scan_cycle=sc, theta_deg=10.0, snr_threshold_db=-10.0
        )

        for comp in ['U', 'V', 'W', 'wind_speed']:
            valid = winds[comp][~np.isnan(winds[comp])]
            if len(valid) > 0:
                print(f"  {comp:12s}: min={valid.min():7.2f}, max={valid.max():7.2f}, "
                      f"mean={valid.mean():7.2f} m/s  ({len(valid)} valid bins)")
            else:
                print(f"  {comp:12s}: no valid data")

        plot_wind_profiles(winds, h_km, sc, save_path=f'wind_profiles_scan{sc}.png')
        write_uvw_ascii(f'UVW_scan{sc}.ascii', winds, h_km, hdr, sc)

    print("\nDone.")
