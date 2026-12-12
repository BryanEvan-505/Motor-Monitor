
import numpy as np
from scipy.signal import find_peaks


def analyze_signal(signal, sampling_frequency):
    """
    Extract time-domain and frequency-domain features
    from a vibration signal.

    Args:
        signal: Array-like vibration samples.
        sampling_frequency: Sampling frequency in Hz.

    Returns:
        Dictionary containing signal metrics and frequency spectrum.
    """

    # 1. Validate input
    if sampling_frequency <= 0:
        raise ValueError("Sampling frequency must be positive.")

    signal = np.asarray(signal, dtype=float)
    signal = signal[np.isfinite(signal)]

    if len(signal) < 16:
        raise ValueError("At least 16 valid samples are required.")

    # 2. Calculate time-domain features
    mean_value = float(np.mean(signal))

    # Remove DC offset for vibration analysis
    centered_signal = signal - mean_value

    rms = float(np.sqrt(np.mean(centered_signal ** 2)))
    standard_deviation = float(np.std(centered_signal))
    peak_amplitude = float(np.max(np.abs(centered_signal)))
    peak_to_peak = float(np.ptp(centered_signal))

    crest_factor = (
        float(peak_amplitude / rms) if rms > 0 else 0.0
    )

    # 3. Calculate frequency spectrum
    window = np.hanning(len(centered_signal))

    windowed_signal = centered_signal * window

    fft_values = np.fft.rfft(windowed_signal)
    frequencies = np.fft.rfftfreq(
        len(centered_signal),
        d=1.0 / sampling_frequency
    )

    amplitudes = (
        2.0 * np.abs(fft_values) / np.sum(window)
    )

    # 4. Identify dominant frequency peaks
    peaks, _ = find_peaks(amplitudes)

    if len(peaks) > 0:
        sorted_peaks = peaks[
            np.argsort(amplitudes[peaks])[::-1]
        ][:5]

        dominant_frequencies = [
            {
                "frequency": float(frequencies[index]),
                "amplitude": float(amplitudes[index])
            }
            for index in sorted_peaks
        ]
    else:
        dominant_frequencies = []

    # 5. Calculate frequency-domain summary features (before downsampling)
    power_spectrum = amplitudes ** 2
    total_power = float(np.sum(power_spectrum))

    spectral_centroid = (
        float(np.sum(frequencies * power_spectrum) / total_power)
        if total_power > 0
        else 0.0
    )
    dominant_peak_amplitude = (
        float(np.max(amplitudes)) if len(amplitudes) > 0 else 0.0
    )

    # 6. Reduce spectrum size for frontend plotting
    max_points = 2000

    if len(frequencies) > max_points:
        indices = np.linspace(
            0,
            len(frequencies) - 1,
            max_points,
            dtype=int
        )

        plot_frequencies = frequencies[indices]
        plot_amplitudes = amplitudes[indices]
    else:
        plot_frequencies = frequencies
        plot_amplitudes = amplitudes

    # 7. Return results
    return {
        "signal_metrics": {
            "mean": mean_value,
            "rms": rms,
            "standard_deviation": standard_deviation,
            "peak_amplitude": peak_amplitude,
            "peak_to_peak": peak_to_peak,
            "crest_factor": crest_factor
        },
        "frequency_features": {
            "dominant_peak_amplitude": dominant_peak_amplitude,
            "spectral_centroid": spectral_centroid
        },
        "frequency_spectrum": {
            "frequencies": plot_frequencies.tolist(),
            "amplitudes": plot_amplitudes.tolist()
        },
        "dominant_frequencies": dominant_frequencies,
        "total_samples": int(len(signal))
    }
