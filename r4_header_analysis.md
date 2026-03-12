# MST Radar .r4 File Header Analysis

## File Information
- **File Name**: `3AU2022SHT1.r4`
- **Header Size**: 128 bytes
- **Data Start Position**: Byte 128

---

## Executive Summary

This analysis examines the header metadata of the MST (Mesosphere-Stratosphere-Troposphere) radar data file. The header reveals a 30MHz radar system configuration with 5-beam scanning capability, capturing atmospheric data on August 3, 2022.

---

## Detailed Field Analysis

### 📡 Radar Configuration

| Parameter | Value | Interpretation |
|-----------|-------|----------------|
| **RFR (Radar Frequency)** | 1 | Operating at **30MHz frequency band** (1=30MHz, 2=53MHz, 3=UHF 8x8, 4=UHF 16x16) |
| **Baud Length** | 1 | Transmission length parameter set to minimum (1) |
| **Range Bins (nrgb)** | 140 | **140 altitude/range bins** - determines vertical resolution and maximum range |
| **FFT Points (nfft)** | 256 | **256-point FFT** for spectral analysis - determines frequency resolution |
| **Coherent Integrations (ncoh)** | 256 | **256 coherent integrations** - improves signal-to-noise ratio through coherent averaging |
| **Incoherent Integrations (nincoh)** | 4 | **4 incoherent integrations** - additional averaging of power spectra |

**Key Insights:**
- High coherent integration count (256) suggests emphasis on weak signal detection
- 140 range bins provide good vertical resolution for atmospheric profiling
- 256-point FFT offers reasonable spectral resolution for Doppler analysis

---

### ⏱️ Timing Parameters

| Parameter | Value | Interpretation |
|-----------|-------|----------------|
| **Inter Pulse Period (IPP)** | 160 µs | Time between consecutive pulses |
| **Pulse Width (PWD)** | 8 µs | Duration of each transmitted pulse |

**Key Insights:**
- **Maximum Unambiguous Range**: `(IPP × c) / 2 = (160×10⁻⁶ × 3×10⁸) / 2 = 24 km`
  - This means the radar can unambiguously measure targets up to 24 km altitude
- **Range Resolution**: `(PWD × c) / 2 = (8×10⁻⁶ × 3×10⁸) / 2 = 1.2 km`
  - Each range bin represents approximately 1.2 km of altitude
- **Pulse Repetition Frequency (PRF)**: `1 / IPP = 1 / 160×10⁻⁶ = 6,250 Hz`
  - High PRF enables good temporal sampling

---

### 📅 Timestamp

| Parameter | Value |
|-----------|-------|
| **Date** | 2022-08-03 (August 3, 2022) |
| **Time** | 17:01:04 (5:01:04 PM) |

**Key Insights:**
- Data captured during afternoon hours
- Summer season in Northern Hemisphere (August)
- Useful for studying diurnal atmospheric variations

---

### 🎯 Beam Information

| Parameter | Value | Interpretation |
|-----------|-------|----------------|
| **Number of Beams (nbeams)** | 5 | **5-beam scanning configuration** |
| **Current Beam** | 6842 | Beam sequence number (indicates this is part of a long observation sequence) |
| **Scan Cycle** | 1 | First scan cycle in the sequence |

**Key Insights:**
- **5-beam configuration** typically includes:
  - 1 vertical beam (zenith)
  - 4 off-zenith beams (typically at ~15° elevation angles in cardinal directions)
- This allows for **3D wind vector estimation** (u, v, w components)
- High beam number (6842) suggests this is from a continuous observation campaign
- Multi-beam scanning enables horizontal wind measurements

---

### 🪟 Observation Windows

| Parameter | Value | Interpretation |
|-----------|-------|----------------|
| **Number of Windows (nwin)** | 0 | No explicit window configuration flag |
| **Window 1 - Offset** | 10 | Starts at range bin 10 |
| **Window 1 - Length** | 140 | Covers 140 range bins |
| **Window 2 - Start** | 0 | Not used (length = 0) |
| **Window 2 - Length** | 0 | Not used |
| **Window 3 - Start** | 0 | Not used (length = 0) |
| **Window 3 - Length** | 0 | Not used |

**Key Insights:**
- Only **Window 1 is active**, covering range bins 10-149 (140 bins total)
- Window offset of 10 suggests skipping the first 10 range bins (likely near-field/ground clutter)
- Effective altitude range: approximately **12-180 km** (assuming ~1.2 km per bin starting from bin 10)
- Single window configuration simplifies data processing

---

### ⚙️ Other Parameters

| Parameter | Value | Interpretation |
|-----------|-------|----------------|
| **Config Flag (cfg)** | 1 | Configuration active |
| **Attenuation (attn)** | 0 | No signal attenuation applied |
| **Data Type (dtype)** | 0 | Standard data format (likely complex IQ or power spectra) |
| **Window for FFT (windn)** | 0 | Default/no windowing function |
| **Number of Pulses (noofpulses)** | 0 | Not specified in header (may be calculated from other parameters) |
| **Operation Mode** | 0 | Standard operation mode |
| **TX IF Frequency** | 0.00 Hz | Intermediate frequency not specified |

**Key Insights:**
- Zero attenuation suggests strong signal conditions or maximum sensitivity
- Data type 0 likely indicates standard complex data format
- No windowing function may lead to spectral leakage (though this is common in radar systems)

---

### 💬 Comments Field

**Raw Comments**: `    5      DBS_CMO_8_1`

**Key Insights:**
- Contains metadata: `DBS_CMO_8_1`
  - **DBS**: Possibly "Doppler Beam Swinging" or "Digital Beam Steering"
  - **CMO**: Could be location/station identifier
  - **8_1**: Version or configuration identifier
- The number "5" may relate to the 5-beam configuration

---

## Data Reading Parameters Summary

For reading the data section of the file:

| Parameter | Value | Purpose |
|-----------|-------|---------|
| **Header Size** | 128 bytes | Skip this many bytes to reach data |
| **Range Bins** | 140 | Number of altitude samples per profile |
| **FFT Points** | 256 | Frequency bins in spectrum |
| **Coherent Integrations** | 256 | Averaging factor for complex data |
| **Incoherent Integrations** | 4 | Additional power spectrum averaging |
| **Number of Beams** | 5 | Total beams in scan sequence |
| **Data Type** | 0 | Format specification for data interpretation |

---

## Implications for Data Processing

### 1. **Data Structure**
- Each beam contains: 140 range bins × 256 FFT points
- With 5 beams, expect 5 complete beam profiles
- Total data points per scan: 5 × 140 × 256 = **179,200 complex values**

### 2. **Altitude Coverage**
- Effective range: ~12-180 km (after skipping first 10 bins)
- Covers **troposphere, stratosphere, and lower mesosphere**
- Range resolution: ~1.2 km per bin

### 3. **Spectral Resolution**
- 256-point FFT provides frequency resolution
- Doppler velocity resolution depends on radar frequency (30 MHz)
- Maximum unambiguous velocity: `±λ × PRF / 4 = ±(10m × 6250 Hz) / 4 ≈ ±15.6 m/s`

### 4. **Signal Quality**
- High coherent integration (256) indicates focus on weak atmospheric echoes
- 4 incoherent integrations provide additional noise reduction
- Zero attenuation suggests good signal conditions

### 5. **Wind Measurement Capability**
- 5-beam configuration enables full 3D wind vector retrieval
- Vertical beam provides vertical wind (w-component)
- Off-zenith beams enable horizontal wind (u, v components)

---

## Recommendations

1. **Data Reading**: Start reading from byte 128, expecting complex data format
2. **Beam Processing**: Process all 5 beams to extract complete wind profile
3. **Range Bins**: Account for the 10-bin offset when mapping to altitude
4. **Spectral Analysis**: Use 256-point FFT for Doppler velocity estimation
5. **Quality Control**: Verify data integrity using the high integration counts

---

## File Characteristics Summary

- **Radar Type**: 30 MHz MST Radar
- **Observation Date**: August 3, 2022, 17:01:04
- **Beam Configuration**: 5-beam scanning (DBS mode)
- **Altitude Range**: ~12-180 km
- **Vertical Resolution**: ~1.2 km
- **Integration**: 256 coherent + 4 incoherent
- **Data Format**: Standard complex (dtype=0)
- **File Structure**: 128-byte header + data section

---

## Conclusion

The header reveals a well-configured MST radar observation with:
- ✅ High-quality signal processing (256 coherent integrations)
- ✅ Good altitude coverage (troposphere to mesosphere)
- ✅ Full 3D wind measurement capability (5-beam system)
- ✅ Appropriate timing parameters for atmospheric profiling

This file appears to be part of a continuous observation campaign (beam #6842) and contains scientifically valuable atmospheric wind and turbulence data.
