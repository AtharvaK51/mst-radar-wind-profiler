# Binary .r4 File Format: Discovery and Reverse Engineering

## Overview

The `.r4` file format is used by the WT-MCRSP-3.0 (Weather Technology Multi-Channel Radar Signal Processor) data acquisition system at NARL Gadanki. This document records the complete format specification as reverse-engineered from the actual data file `3AU2022SHT1.r4`.

## Critical Discovery: Interleaved Block Headers

### The Bug in the Original Code

The original `read_radar_beam()` function assumed a simple file layout:

```
[128-byte header] [all data for all beams contiguously]
```

It sought to `offset = 128 + beam_index * beam_size` and read contiguously. **This was fundamentally wrong.**

### Actual File Structure

The file is organized as **fixed-size blocks**, each preceded by its own 128-byte header:

```
Block 0:  [128-byte header] [286,720 bytes of I/Q data]
Block 1:  [128-byte header] [286,720 bytes of I/Q data]
Block 2:  [128-byte header] [286,720 bytes of I/Q data]
...
Block 164:[128-byte header] [286,720 bytes of I/Q data]
```

**Each block's header contains different values** for the `beam` and `scan_cycle` fields, identifying which beam direction and scan cycle that block belongs to.

### How This Was Discovered

1. **File size arithmetic**: 47,329,920 bytes / 286,848 bytes = exactly 165.0 — a perfect integer, strongly suggesting uniform block sizes.
2. **Block size derivation**: 128 (header) + 256 (nfft) x 140 (nrgb) x 8 (bytes per I/Q pair) = 286,848.
3. **Header scanning**: Parsing the 128-byte header at every `i * 286,848` offset revealed that each block has a distinct `beam` field and `scan_cycle` field.
4. **Pattern recognition**: The first 20 blocks showed a clear repeating pattern of 5 beam directions x 4 nicoh groups.

### Impact on Data Reading

- **Old code**: Only beam 0, group 0 was read correctly (by accident, since it starts right after the first header). All other data was garbage — the reader was interpreting header bytes as I/Q data.
- **New code**: `read_block_headers()` scans all 165 blocks to build a lookup table, then `read_radar_beam()` seeks to the correct block offsets.

---

## Complete Header Specification (128 bytes)

All fields are **little-endian signed short integers** (2 bytes each) unless noted.

| Byte Offset | Field Name | Value in File | Description |
|-------------|------------|---------------|-------------|
| 0-2 | `radar_type` | 1 | Radar system (1=30MHz, 2=53MHz, 3=UHF 8x8, 4=UHF 16x16) |
| 2-4 | `baud_length` | 1 | Baud length in microseconds (for coded pulses) |
| 4-6 | `nrgb` | 140 | Number of range gate bins |
| 6-8 | `nfft` | 256 | Number of FFT points (time samples per coherent group) |
| 8-10 | `ncoh` | 256 | Number of coherent integrations (done in hardware) |
| 10-12 | `nicoh` | 4 | Number of incoherent integrations (spectral averages) |
| 12-14 | `ipp` | 160 | Inter-Pulse Period in microseconds |
| 14-16 | `pwd` | 8 | Pulse width in microseconds |
| 16-18 | `cflg` | 1 | Coded pulse flag (0=uncoded, 1=coded) |
| 18-20 | `nwin` | 0 | Number of observation windows (0 = use default) |
| 20-22 | `w1start` | 10 | Window 1 start range bin offset |
| 22-24 | `w1nrgb` | (varies) | Window 1 number of range bins |
| 24-26 | `w2start` | 0 | Window 2 start (unused) |
| 26-28 | `w2nrgb` | 0 | Window 2 range bins (unused) |
| 28-30 | `w3start` | 0 | Window 3 start (unused) |
| 30-32 | `w3nrgb` | 0 | Window 3 range bins (unused) |
| 32-34 | `year` | 22 | Year (2-digit) |
| 34-36 | `month` | 8 | Month |
| 36-38 | `day` | 3 | Day |
| 38-40 | `hour` | 17 | Hour (UTC or IST) |
| 40-42 | `nbeams` | 5 | Number of beams in the DBS cycle |
| 42-44 | `beam` | varies | Beam position ID (changes per block) |
| 44-46 | `scan_cycle` | varies | Scan cycle number (changes per block) |
| 46-48 | `attn` | 0 | Receiver attenuation in dB |
| ... | ... | ... | (remaining fields mostly unused/reserved) |
| 114-127 | `comment` | "DBS_CMO_8_160" | ASCII comment string (radar mode) |

### Fields That Change Per Block

Only `beam` (bytes 42-44) and `scan_cycle` (bytes 44-46) vary between blocks. All other header fields are constant across the entire file.

---

## Beam ID Mapping

The `beam` field in each header contains a numeric ID that maps to a physical beam direction:

| Beam Direction | Beam ID | Direction Index | Physical Meaning |
|---------------|---------|-----------------|------------------|
| East | 6842 | 0 | 10 deg off-zenith, eastward |
| West | 7022 | 1 | 10 deg off-zenith, westward |
| Zenith | 1 | 2 | Vertical (straight up) |
| North | 6932 | 3 | 10 deg off-zenith, northward |
| South | 7112 | 4 | 10 deg off-zenith, southward |

These beam IDs likely encode beam steering phase settings internally. The zenith beam has ID=1 (trivial — no phase steering needed), while the off-zenith beams have large IDs encoding the phased array steering angles.

---

## Block Organization Within the File

### Per-Scan-Cycle Layout (20 blocks)

```
Blocks  0- 3: East beam,   nicoh groups 0-3
Blocks  4- 7: West beam,   nicoh groups 0-3
Blocks  8-11: Zenith beam, nicoh groups 0-3
Blocks 12-15: North beam,  nicoh groups 0-3
Blocks 16-19: South beam,  nicoh groups 0-3
```

Each beam direction has `nicoh = 4` consecutive blocks. One complete scan cycle = 5 beams x 4 groups = 20 blocks.

### Full File Layout

```
Blocks   0- 19: Scan cycle 1 (complete)
Blocks  20- 39: Scan cycle 2 (complete)
Blocks  40- 59: Scan cycle 3 (complete)
Blocks  60- 79: Scan cycle 4 (complete)
Blocks  80- 99: Scan cycle 5 (complete)
Blocks 100-119: Scan cycle 6 (complete)
Blocks 120-139: Scan cycle 7 (complete)
Blocks 140-159: Scan cycle 8 (complete)
Blocks 160-164: Scan cycle 9 (partial — only 5 blocks = East beam only)
```

Total: 165 blocks = 8 complete scan cycles + 1 partial.

---

## Data Section Format (per block)

Each block contains `nfft = 256` frames of I/Q data. Each frame contains `nrgb = 140` range bins.

### Frame Layout (1,120 bytes per frame)

```
Frame k:
  I[0], I[1], ..., I[139],    ← 140 in-phase samples (int32 each = 560 bytes)
  Q[0], Q[1], ..., Q[139]     ← 140 quadrature samples (int32 each = 560 bytes)
```

Total frame size = 140 x 2 x 4 = 1,120 bytes.

### Block Data Layout

```
Block data (286,720 bytes):
  Frame 0:   I[0..139], Q[0..139]
  Frame 1:   I[0..139], Q[0..139]
  ...
  Frame 255: I[0..139], Q[0..139]
```

Total: 256 frames x 1,120 bytes = 286,720 bytes. Plus 128-byte header = 286,848 bytes per block.

---

## Range Resolution Bug

### The Problem

The original code calculated range resolution using the pulse width (`pwd`):

```python
range_res = (pwd_s * C) / 2  # pwd = 8 us → range_res = 1,200 m
```

This produced a height range of 12 - 180 km, which is physically nonsensical (the troposphere only extends to ~15 km, and the radar's maximum unambiguous range is 24 km).

### The Fix

The file uses **coded pulses** (`cflg = 1`). With pulse coding, the range resolution is determined by the **baud length** (sub-pulse duration), not the overall pulse width:

```python
if cflg == 1:
    range_res = (baud_length * 1e-6 * C) / 2  # baud = 1 us → range_res = 150 m
```

### Corrected vs. Incorrect Heights

| | Incorrect (pwd) | Correct (baud) |
|--|-----------------|-----------------|
| Range resolution | 1,200 m (1.2 km) | 150 m (0.15 km) |
| First gate height | 12.0 km | 1.5 km |
| Last gate height | 178.8 km | 22.35 km |
| Physical validity | Impossible | Matches reference data |

The corrected height range of 1.5 - 22.35 km matches the reference UVW output file (1.5 - 21.3 km) almost exactly.

---

## Pulse Coding Explanation

The radar transmits an 8-microsecond pulse that is internally phase-coded with 8 sub-pulses (bauds) of 1 microsecond each. On reception, the decoder (matched filter) cross-correlates the received signal with the code, compressing the 8 us pulse into a 1 us resolution element. This achieves:

- **High average power** (from the 8 us pulse) for detecting weak atmospheric echoes
- **Fine range resolution** (150 m from the 1 us baud) for resolving atmospheric layers

The specific coding scheme (from the AIR specifications) is complementary code pairs, which provide perfect sidelobe cancellation — critical for MST radars where echoes from the strong lower atmosphere would otherwise contaminate the weak upper atmosphere signals.
