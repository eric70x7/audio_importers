#!/usr/bin/env python3
"""
QSC Mixer to Reaper Import Script v3
Accepts a session name as a single argument.
Source: /Volumes/TM30/<session_name>.tmRecord
Dest: ./<session_name>/ (in current directory)
"""

import os
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def parse_xml(xml_path):
    """Parse DIRECProject.xml to extract track information."""
    try:
        tree = ET.parse(xml_path)
        root = tree.getroot()
    except ET.ParseError as e:
        print(f"Error parsing XML file: {e}")
        sys.exit(1)
    
    tracks = []
    for track_elem in root.findall('.//Track'):
        track_name = track_elem.get('Name')
        friendly_name = track_elem.get('FriendlyName', track_name)
        num_regions = int(track_elem.get('NumRegions', 0))
        
        regions = []
        for region_elem in track_elem.findall('Region'):
            region_name = region_elem.get('Name')
            regions.append(region_name)
        
        tracks.append({
            'name': track_name,
            'friendly_name': friendly_name,
            'num_regions': num_regions,
            'regions': regions
        })
    
    return tracks


def sanitize_filename(name):
    """Remove characters that might cause issues in filenames."""
    # Replace spaces and special chars with underscores
    sanitized = name.replace(' ', '_').replace('/', '_').replace('\\', '_')
    sanitized = ''.join(c for c in sanitized if c.isalnum() or c in '_.-')
    return sanitized


def copy_and_rename_by_region(source_root, dest_root, tracks):
    """Copy WAV files organized by Region number."""
    copied_files = []
    errors = []
    
    # Determine max regions across all tracks
    max_regions = max((track['num_regions'] for track in tracks), default=0)
    
    if max_regions == 0:
        print("No audio regions found in the XML.")
        return [], ["No audio regions found."]

    # Create Region directories
    for i in range(1, max_regions + 1):
        region_dir = dest_root / f"Region{i}"
        region_dir.mkdir(parents=True, exist_ok=True)
    
    # Process each track
    for track in tracks:
        track_num = track['name'].replace('Track ', '')
        friendly_name = sanitize_filename(track['friendly_name'])
        track_dir = f"Track{track_num}"
        
        # Skip empty tracks
        if track['num_regions'] == 0:
            print(f"Skipping {track['name']} ({friendly_name}) - No audio regions")
            continue
        
        # Source track directory
        source_track_dir = source_root / track_dir
        
        if not source_track_dir.exists():
            errors.append(f"Source directory not found: {source_track_dir}")
            continue
        
        # Copy each region file to corresponding Region directory
        for i, region_name in enumerate(track['regions'], 1):
            source_file = source_track_dir / region_name
            
            if not source_file.exists():
                errors.append(f"File not found: {source_file}")
                continue
            
            # Destination: Region{i}/FriendlyName.wav
            region_dir = dest_root / f"Region{i}"
            new_filename = f"{friendly_name}.wav"
            dest_file = region_dir / new_filename
            
            # Handle duplicate friendly names (if any)
            if dest_file.exists():
                # Add track number to disambiguate
                base_name = friendly_name
                counter = 1
                while dest_file.exists():
                    new_filename = f"{base_name}_{track_num.zfill(2)}.wav"
                    dest_file = region_dir / new_filename
                    counter += 1
            
            try:
                shutil.copy2(source_file, dest_file)
                copied_files.append({
                    'source': str(source_file),
                    'destination': str(dest_file),
                    'track': track['friendly_name'],
                    'region': i
                })
                print(f"Copied: {region_name} → Region{i}/{new_filename}")
            except Exception as e:
                errors.append(f"Error copying {source_file}: {e}")
    
    return copied_files, errors


def main():
    # 1. Validate Arguments
    if len(sys.argv) != 2:
        print("Usage: python3 qsc_to_reaper.py <session_name>")
        print("Example: python3 qsc_to_reaper.py 20260312")
        sys.exit(1)
    
    session_name = sys.argv[1]
    
    # 2. Define Paths
    # Source: /Volumes/TM30/<session_name>.tmRecord
    source_root = Path(f"/Volumes/TM30/{session_name}.tmRecord")
    
    # Dest: Current directory / <session_name>
    dest_root = Path(session_name)
    
    # 3. Verify Source Exists
    if not source_root.exists():
        print(f"Error: Source directory not found at {source_root}")
        print("Please ensure the QSC drive is mounted at /Volumes/TM30/")
        sys.exit(1)
    
    xml_path = source_root / "DIRECProject.xml"
    if not xml_path.exists():
        print(f"Error: XML file not found at {xml_path}")
        sys.exit(1)
    
    print("=" * 60)
    print(f"Processing Session: {session_name}")
    print("=" * 60)
    print(f"Source: {source_root}")
    print(f"Destination: {dest_root.absolute()}")
    
    # 4. Parse XML
    tracks = parse_xml(xml_path)
    print(f"\nFound {len(tracks)} tracks in XML")
    
    # 5. Create Destination Folder
    dest_root.mkdir(parents=True, exist_ok=True)
    
    # 6. Copy Files
    print("\nCopying files by Region...")
    copied_files, errors = copy_and_rename_by_region(source_root, dest_root, tracks)
    
    # 7. Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"Files copied: {len(copied_files)}")
    print(f"Errors: {len(errors)}")
    
    if errors:
        print("\nErrors encountered:")
        for error in errors:
            print(f"  - {error}")
    
    print(f"\nReady for Reaper import: {dest_root.absolute()}")
    print("=" * 60)


if __name__ == "__main__":
    main()