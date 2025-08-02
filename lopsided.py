import tkinter as tk
from tkinter import ttk
import numpy as np
import sounddevice as sd
import threading

SAMPLE_RATE = 44100  # Hz
CHANNELS = 2         # Stereo output

def generate_sine_wave(freq, duration, sample_rate):
    """Generates a sine wave signal."""
    t = np.linspace(0, duration, int(sample_rate * duration), endpoint=False)
    return np.sin(2 * np.pi * freq * t)

def generate_white_noise(duration, sample_rate, amplitude=0.1):
    """Generates a white noise signal."""
    return amplitude * np.random.uniform(-1, 1, int(sample_rate * duration))

def mix_audio(signal1, signal2, w1, w2):
    """Mixes two audio signals with given weights."""
    return w1 * signal1 + w2 * signal2

def apply_fade_envelope(signal):
    """Applies a simple fade in/out envelope to a signal."""
    length = len(signal)
    t = np.linspace(0, np.pi, length)
    envelope = np.sin(t)  # Smooth fade in/out
    return signal * envelope

def play_tone_with_noise_live(get_freq1, get_freq2, get_w1, get_w2, get_noise_level, get_fade_period, get_pan_level, duration_sec, stop_event):
    """
    Generates and plays a live audio stream with two sine waves, white noise,
    and a real-time panning effect.
    """
    sample_rate = SAMPLE_RATE
    stream = sd.OutputStream(samplerate=sample_rate, channels=CHANNELS, dtype='float32')
    stream.start()

    total_samples = int(duration_sec * sample_rate)
    played_samples = 0

    while played_samples < total_samples:
        if stop_event.is_set():
            break

        # Get current values from sliders/inputs
        freq1 = get_freq1()
        freq2 = get_freq2()
        w1 = get_w1()
        w2 = get_w2()
        noise_level = get_noise_level()
        fade_period = get_fade_period()
        pan_level = get_pan_level()

        # Normalize weights for sine waves
        total_w = w1 + w2
        if total_w == 0:
            w1, w2 = 0.75, 0.25
        else:
            w1 /= total_w
            w2 /= total_w

        chunk_duration = fade_period
        samples_per_chunk = int(sample_rate * chunk_duration)

        if played_samples + samples_per_chunk > total_samples:
            samples_per_chunk = total_samples - played_samples
            chunk_duration = samples_per_chunk / sample_rate

        # Generate mono audio chunk
        sine1 = generate_sine_wave(freq1, chunk_duration, sample_rate)
        sine2 = generate_sine_wave(freq2, chunk_duration, sample_rate)
        mixed_sine = mix_audio(sine1, sine2, w1, w2)
        noise = generate_white_noise(chunk_duration, sample_rate, amplitude=noise_level)
        final_chunk_mono = mixed_sine + noise

        # Apply fade envelope
        final_chunk_mono = apply_fade_envelope(final_chunk_mono)

        # Normalize the signal to prevent clipping
        max_val = np.max(np.abs(final_chunk_mono))
        if max_val > 1:
            final_chunk_mono = final_chunk_mono / max_val

        # Panning logic using a simple equal-power curve
        # Pan = -1 (full left), 0 (center), 1 (full right)
        pan_theta = (pan_level + 1) * (np.pi / 4)
        gain_left = np.cos(pan_theta)
        gain_right = np.sin(pan_theta)

        # Create stereo chunk
        final_chunk_stereo = np.zeros((len(final_chunk_mono), CHANNELS))
        final_chunk_stereo[:, 0] = final_chunk_mono * gain_left   # Left channel
        final_chunk_stereo[:, 1] = final_chunk_mono * gain_right  # Right channel

        stream.write(final_chunk_stereo.astype(np.float32))
        played_samples += samples_per_chunk

    stream.stop()
    stream.close()

class TinnitusApp:
    def __init__(self, root):
        self.root = root
        root.title("Tinnitus Tone + Noise Player")

        self.is_playing = False
        self.stop_event = threading.Event()

        # UI Layout
        main_frame = ttk.Frame(root, padding="10")
        main_frame.grid(column=0, row=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # Frequency 1
        ttk.Label(main_frame, text="Frequency 1 (Hz):").grid(column=0, row=0, sticky='w', pady=5)
        self.freq1_var = tk.DoubleVar(value=4456)
        ttk.Entry(main_frame, textvariable=self.freq1_var, width=10).grid(column=1, row=0, sticky='w')

        # Frequency 2
        ttk.Label(main_frame, text="Frequency 2 (Hz):").grid(column=0, row=1, sticky='w', pady=5)
        self.freq2_var = tk.DoubleVar(value=11605)
        ttk.Entry(main_frame, textvariable=self.freq2_var, width=10).grid(column=1, row=1, sticky='w')

        # Weight Frequency 1
        ttk.Label(main_frame, text="Weight Frequency 1:").grid(column=0, row=2, sticky='w', pady=5)
        self.weight1_var = tk.DoubleVar(value=0.75)
        ttk.Scale(main_frame, from_=0, to=1, variable=self.weight1_var, orient='horizontal').grid(column=1, row=2, sticky='ew')

        # Weight Frequency 2
        ttk.Label(main_frame, text="Weight Frequency 2:").grid(column=0, row=3, sticky='w', pady=5)
        self.weight2_var = tk.DoubleVar(value=0.25)
        ttk.Scale(main_frame, from_=0, to=1, variable=self.weight2_var, orient='horizontal').grid(column=1, row=3, sticky='ew')

        # White Noise Level
        ttk.Label(main_frame, text="White Noise Level:").grid(column=0, row=4, sticky='w', pady=5)
        self.noise_var = tk.DoubleVar(value=0.05)
        ttk.Scale(main_frame, from_=0, to=0.5, variable=self.noise_var, orient='horizontal').grid(column=1, row=4, sticky='ew')

        # Duration
        ttk.Label(main_frame, text="Duration (seconds):").grid(column=0, row=5, sticky='w', pady=5)
        self.duration_var = tk.IntVar(value=10)
        ttk.Entry(main_frame, textvariable=self.duration_var, width=10).grid(column=1, row=5, sticky='w')

        # Fade Period
        ttk.Label(main_frame, text="Fade Period (seconds):").grid(column=0, row=6, sticky='w', pady=5)
        self.fade_period_var = tk.DoubleVar(value=0.5)
        ttk.Scale(main_frame, from_=0.1, to=2.0, variable=self.fade_period_var, orient='horizontal').grid(column=1, row=6, sticky='ew')

        # Pan Control
        ttk.Label(main_frame, text="Pan:").grid(column=0, row=7, sticky='w', pady=5)
        self.pan_var = tk.DoubleVar(value=0)
        ttk.Scale(main_frame, from_=-1, to=1, variable=self.pan_var, orient='horizontal').grid(column=1, row=7, sticky='ew')

        # Buttons
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(column=0, row=8, columnspan=2, pady=10)
        self.play_button = ttk.Button(button_frame, text="Play", command=self.start_playing)
        self.play_button.grid(column=0, row=0, padx=5)
        self.stop_button = ttk.Button(button_frame, text="Stop", command=self.stop_playing, state='disabled')
        self.stop_button.grid(column=1, row=0, padx=5)

        # Status Label
        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(main_frame, textvariable=self.status_var).grid(column=0, row=9, columnspan=2, pady=5)

        main_frame.columnconfigure(1, weight=1)

    def start_playing(self):
        if self.is_playing:
            return

        freq1 = self.freq1_var.get()
        freq2 = self.freq2_var.get()
        duration_sec = self.duration_var.get()
        fade_period = self.fade_period_var.get()

        if freq1 <= 0 or freq2 <= 0 or duration_sec <= 0 or fade_period <= 0:
            self.status_var.set("All inputs must be positive!")
            return

        self.stop_event.clear()
        self.is_playing = True
        self.play_button.config(state='disabled')
        self.stop_button.config(state='normal')
        self.status_var.set("Playing...")

        threading.Thread(target=self._play_audio_thread_live, daemon=True).start()

    def _play_audio_thread_live(self):
        try:
            play_tone_with_noise_live(
                lambda: self.freq1_var.get(),
                lambda: self.freq2_var.get(),
                lambda: self.weight1_var.get(),
                lambda: self.weight2_var.get(),
                lambda: self.noise_var.get(),
                lambda: self.fade_period_var.get(),
                lambda: self.pan_var.get(),
                self.duration_var.get(),
                self.stop_event
            )
        except Exception as e:
            self.status_var.set(f"Error: {e}")
        finally:
            self.is_playing = False
            self.play_button.config(state='normal')
            self.stop_button.config(state='disabled')
            self.status_var.set("Finished")

    def stop_playing(self):
        if self.is_playing:
            self.stop_event.set()
            self.status_var.set("Stopping...")

if __name__ == "__main__":
    root = tk.Tk()
    app = TinnitusApp(root)
    root.mainloop()
