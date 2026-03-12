# WT-MCRSP-3.0 Data Header Format Analysis

## Overview

This document provides a detailed analysis of the 128-byte data header format used in files created by the WT-MCRSP-3.0 Application Software. The header appears only once at the beginning of the file, followed by frame data without individual frame headers, in files with extensions `.m`, `.dn`, and `.wbn`.

## File Structure

The radar data file follows this structure:
1. **File Header (128 bytes)**: Contains radar configuration and metadata (appears only once at the beginning)
2. **Frame Data**: Continuous sequence of frames without individual headers
   - Each frame contains I and Q data samples
   - Frame size depends on the number of range bins (nrgb) specified in the header
   - Frame size = nrgb × 8 bytes (4 bytes I + 4 bytes Q per sample)

## Data Header Structure (128 bytes)

The header consists of multiple `short int` fields (2 bytes each), one `float` field (4 bytes), and two `char` fields for comments.

### Radar Configuration Parameters

| Field Name | Data Type | Description | Notes |
|------------|-----------|-------------|-------|
| Radar Type | short int | Identifies the radar type | 30MHz=1, 53MHz=2, UHF 8x8=3, UHF 16x16=4 |
| baudlength | short int | Baud length of transmission | - |
| nrgb | short int | Number of Range bins | - |
| nfft | short int | Number of FFT points | - |
| ncoh | short int | Number of Coherent integrations | - |
| nicoh | short int | Number of Incoherent integrations | - |
| ipp | short int | Inter pulse period | - |
| pwd | short int | Pulse width in microseconds | - |
| cflg | short int | Code flag | - |

### Observation Window Parameters

| Field Name | Data Type | Description | Status |
|------------|-----------|-------------|--------|
| nwin | short int | Number of observation windows | Active |
| w1start | short int | Window1 start | Active |
| w1len | short int | Window1 length | Active |
| w2start | short int | Window2 start | Not used |
| w2len | short int | Window2 length | Not used |
| w3start | short int | 3rd window of observation | Not used |
| w3len | short int | 3rd window length | Not used |

### Timestamp Information

| Field Name | Data Type | Description |
|------------|-----------|-------------|
| year | short int | Year |
| month | short int | Month |
| day | short int | Day |
| hour | short int | Hour |
| min | short int | Minute |
| sec | short int | Seconds |

### Beam Scanning Parameters

| Field Name | Data Type | Description |
|------------|-----------|-------------|
| nbeams | short int | Number of beams in a beam scan cycle |
| beam | short int | Beam position (current) |
| scancycle | short int | Number of the beam scan cycle in progress |

### Signal Processing Parameters

| Field Name | Data Type | Description | Status |
|------------|-----------|-------------|--------|
| attn | short int | Receiver attenuation level | Not used |
| simrange1 | short int | Simulated signal range | Active |
| txpower | short int | TX power | Active |
| winfn | short int | Window function used for FFT | Active |
| noofpulses | short int | Number of pulses in transmission | Not used |
| dtype | short int | Data type | Active |

### Pulse Delay Parameters (All Not Used)

| Field Name | Data Type | Description | Status |
|------------|-----------|-------------|--------|
| pulsedelay[9] | short int | Pulse delay from starting | Not used |
| stc_win | short int | STC window length | Not used |
| pulsedelay10 | short int | Tenth pulse delay | Not used |
| pulsedelay11 | short int | Eleventh pulse delay | Not used |
| stc_win_start | short int | STC window start | Not used |

### Advanced Features (All Not Used)

| Field Name | Data Type | Description | Status |
|------------|-----------|-------------|--------|
| simrange2 | short int | Simulated signal - 2 range | Not used |
| noOfFreq | short int | Number of frequencies used in Tx seq. of IPP | Not used |
| txIFFreq[4] | float | IF values used in Transmission | Not used |
| operationMode | short int | Whether DBS/SDI etc. | Not used |
| adptiveRefRange | short int | Adaptive reference range | Not used |
| adaptiveRefLevel | short int | % of the maximum | Not used |

### Comment Fields

| Field Name | Data Type | Description | Status |
|------------|-----------|-------------|--------|
| commentCode | char | Comments of 256 type can be stored | Currently stores RADAR Mode |
| comment[13] | char | User defined comments on experiment | Not used |

## Key Observations

### Active Parameters
The following parameters are actively used in the current implementation:
- Radar type identification and basic transmission parameters
- Range and FFT configuration
- Coherent and incoherent integration settings
- Single observation window (Window1)
- Complete timestamp information
- Beam scanning functionality
- Signal range simulation
- TX power and FFT windowing

### Unused Parameters
Several parameter categories are marked as "not used":
- Window 2 and Window 3 parameters (only Window1 is active)
- Receiver attenuation
- Multiple pulse delay parameters
- STC (Sensitivity Time Control) window parameters
- Simulated signal range 2
- Frequency hopping/diversity features (noOfFreq, txIFFreq)
- Advanced operation modes (DBS/SDI)
- Adaptive processing parameters
- User-defined comment field

### Design Insights

1. **Multiple Window Support**: The header supports up to 3 observation windows, but only the first is currently utilized.

2. **Pulse Delay Array**: An array of 11 pulse delay parameters exists but is unused, suggesting potential for more complex pulse sequences.

3. **Frequency Diversity**: The presence of `noOfFreq` and `txIFFreq[4]` indicates the system was designed to support transmission sequences with multiple frequencies (possibly for frequency diversity or frequency hopping).

4. **Operation Modes**: The `operationMode` field suggests support for different radar operating modes like DBS (Doppler Beam Swinging) or SDI (Spaced Antenna Interferometry).

5. **Adaptive Processing**: Fields for adaptive reference range and level indicate planned support for adaptive signal processing techniques.

## Radar Type Codes

- **1**: 30MHz radar
- **2**: 53MHz radar
- **3**: UHF 8x8 configuration
- **4**: UHF 16x16 configuration

## Header Size Calculation

With predominantly `short int` (2 bytes) fields:
- Approximately 40+ short int fields = ~80 bytes
- 1 float field (4 bytes for txIFFreq array)
- 2 char arrays for comments (~269 bytes based on description)

The total sums to 128 bytes as specified, though the exact allocation of the comment fields would complete the structure.

## Recommendations

1. **Documentation**: Clearly document which parameters are reserved for future use vs. deprecated.
2. **Version Control**: Consider adding a version field to track header format changes.
3. **Future Extensions**: The unused parameters provide good extensibility for adding features like frequency diversity, adaptive processing, or multiple simultaneous observation windows without breaking backward compatibility.
