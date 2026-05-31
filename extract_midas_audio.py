#!/Users/eric/opt/anaconda3/bin/python
 
import os
import sys
import glob
import subprocess
import shutil
import re
from pathlib import Path

# Configuration
EXPECTED_CHANNELS = 32
# Threshold: 0.001 is approx -60dB. 
# If you want to be stricter (catch more silence), lower this (e.g., 0.0001).
# If you want to be looser (keep very quiet audio), raise this (e.g., 0.01).
SILENCE_THRESHOLD_RMS = 0.001 

def get_wav_files(directory):
    """Find all .WAV files in a specific directory (non-recursive)."""
    pattern = os.path.join(directory, "*.WAV")
    files = glob.glob(pattern)
    files += glob.glob(os.path.join(directory, "*.wav"))
    return sorted(list(set(files)))

def check_silence(file_path, threshold=SILENCE_THRESHOLD_RMS):
    """
    Robustly check if a file is silent using sox stat.
    Returns True if silent, False if has audio.
    """
    try:
        # Run sox stat
        cmd_stat = ['sox', str(file_path), '-n', 'stat']
        result = subprocess.run(cmd_stat, capture_output=True, text=True)
        
        if result.returncode != 0:
            # If sox fails to read the file, assume it's not silent (or handle as error)
            # print(f"[WARN] SoX stat failed for {file_path}: {result.stderr}")
            return False

        output = result.stdout
        
        # Helper to extract a float value from a line like "RMS amplitude  : 0.000000"
        def get_value_from_line(line):
            # Regex to find a number after the colon
            match = re.search(r':\s*([0-9.]+)', line)
            if match:
                try:
                    return float(match.group(1))
                except ValueError:
                    return None
            return None

        rms_val = None
        peak_val = None

        for line in output.split('\n'):
            if 'RMS amplitude' in line:
                rms_val = get_value_from_line(line)
            elif 'Peak amplitude' in line:
                peak_val = get_value_from_line(line)

        # If we couldn't get values, assume not silent (fail-safe)
        if rms_val is None and peak_val is None:
            return False

        # Check Silence Criteria
        # 1. If RMS is below threshold
        if rms_val is not None and rms_val < threshold:
            return True
        
        # 2. If Peak is effectively zero (stricter check)
        # Sometimes RMS might be tiny but non-zero due to noise floor, but Peak is 0.
        if peak_val is not None and peak_val < threshold:
            return True

        return False

    except Exception as e:
        print(f"[WARN] Error checking silence for {file_path}: {e}")
        return False

def process_subdirectory(subdir_path):
    """Process a single subdirectory. Assumes 32 channels per file."""
    print(f"\n{'='*40}")
    print(f"Processing: {subdir_path.name}")
    print(f"{'='*40}")

    wav_files = get_wav_files(str(subdir_path))
    
    if not wav_files:
        print(f"[WARN] No WAV files found in {subdir_path}, skipping.")
        return

    print(f"Found {len(wav_files)} WAV files.")

    # Create a temp directory for intermediate channel files
    temp_dir = subdir_path / "temp_channels"
    temp_dir.mkdir(exist_ok=True)

    # Step 1: Extract all 32 channels from every file
    print("=== Extracting 32 channels from each file ===")
    for i, file_path in enumerate(wav_files):
        base_name = Path(file_path).stem
        print(f"  Processing [{i+1}/{len(wav_files)}]: {base_name}")
        
        for ch in range(1, EXPECTED_CHANNELS + 1):
            temp_out = temp_dir / f"{base_name}_ch{ch:02d}.wav"
            cmd = ['sox', file_path, str(temp_out), 'remix', str(ch)]
            try:
                subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            except subprocess.CalledProcessError as e:
                print(f"  [ERROR] Failed to extract channel {ch} from {file_path}")

    # Step 2: Concatenate (or copy) channels by position
    subdir_name = subdir_path.name
    
    print("=== Processing final output channels (1-32) ===")
    for ch in range(1, EXPECTED_CHANNELS + 1):
        pattern = str(temp_dir / f"*_ch{ch:02d}.wav")
        channel_files = sorted(glob.glob(pattern))
        
        if not channel_files:
            print(f"  [SKIP] No extracted files found for channel {ch}.")
            continue

        output_filename = f"{subdir_name}_ch{ch:02d}.wav"
        output_path = subdir_path / output_filename
        
        num_files = len(channel_files)
        
        if num_files == 1:
            print(f"  Channel {ch}: 1 file found -> Copying")
            try:
                shutil.copy2(channel_files[0], output_path)
            except Exception as e:
                print(f"  [ERROR] Failed to copy channel {ch}: {e}")
                continue
        else:
            print(f"  Channel {ch}: {num_files} files found -> Concatenating")
            cmd_concat = ['sox'] + channel_files + [str(output_path)]
            try:
                subprocess.run(cmd_concat, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            except subprocess.CalledProcessError as e:
                print(f"  [ERROR] Failed to concatenate channel {ch}: {e}")
                continue

        # --- SILENCE CHECK LOGIC ---
        is_silent = check_silence(output_path)
        
        if is_silent:
            print(f"  [SKIP] Channel {ch} is silent (RMS/Peak below threshold). Removing output.")
            output_path.unlink()
        else:
            try:
                dur_res = subprocess.run(['soxi', '-D', str(output_path)], capture_output=True, text=True)
                duration = dur_res.stdout.strip()
                print(f"  [OK] Created: {output_filename} ({duration}s)")
            except:
                print(f"  [OK] Created: {output_filename}")

    # Cleanup temp directory
    print("=== Cleaning up ===")
    if temp_dir.exists():
        shutil.rmtree(temp_dir)
    print("Temp files removed.")

def main():
    if len(sys.argv) < 2:
        print("Usage: python script.py <target_directory>")
        print("       First copy directories of Midas audio into subdirectories ")
        print("       of the <target_directory>")
              
        sys.exit(1)

    target_dir = Path(sys.argv[1])
    if not target_dir.exists() or not target_dir.is_dir():
        print(f"Error: Directory '{target_dir}' does not exist.")
        sys.exit(1)

    print(f"Target directory: {target_dir}")
    subdirs = [d for d in target_dir.iterdir() if d.is_dir()]
    
    if not subdirs:
        print("No subdirectories found.")
        return

    print(f"Found {len(subdirs)} subdirectories to process.")

    for subdir in sorted(subdirs):
        process_subdirectory(subdir)

    print("\n" + "="*40)
    print("ALL PROCESSING COMPLETE")
    print("="*40)

if __name__ == "__main__":
    main()