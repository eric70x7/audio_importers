#!/bin/zsh

# ============================================================================
# Channel Extraction and Concatenation Script (zsh compatible)
# ============================================================================

# === CONFIGURATION ===
INPUT_PATTERN="*.WAV"
sTEMP_DIR="./temp_channels"
OUTPUT_PREFIX="channel_"
VERBOSE=true
# ======================

log() {
    if [ "$VERBOSE" = "true" ]; then
        echo "[INFO] $1"
    fi
}

warn() {
    echo "[WARN] $1"
}

error() {
    echo "[ERROR] $1"
    exit 1
}

# === STEP 1: Find input files ===
log "Scanning for WAV files matching: $INPUT_PATTERN"

# zsh glob with (N) for safe empty match
FILES=(${~INPUT_PATTERN}(N))

if [ ${#FILES} -eq 0 ]; then
    error "No WAV files found matching pattern: $INPUT_PATTERN"
    cd $wd
    return
fi

log "Found ${#FILES} WAV files:"
for f in $FILES; do
    log "  - $f"
done

# === STEP 2: Determine maximum channel count ===
MAX_CHANNELS=0
for f in $FILES; do
    # Get channel count - strip any whitespace
    CHANNELS=$(soxi -c "$f" 2>/dev/null | tr -d '[:space:]')
    
    if [ -z "$CHANNELS" ]; then
        warn "Could not read channel count for $f, skipping"
        continue
    fi
    
    # Validate it's actually a number
    if ! [[ "$CHANNELS" =~ ^[0-9]+$ ]]; then
        warn "Invalid channel count '$CHANNELS' for $f, skipping"
        continue
    fi
    
    if [ "$CHANNELS" -gt "$MAX_CHANNELS" ]; then
        MAX_CHANNELS=$CHANNELS
    fi
    log "  $f: $CHANNELS channels"
done

if [ "$MAX_CHANNELS" -lt 1 ]; then
    error "Could not determine channel count from any valid input files"
    cd $wd
    return
fi

log "Maximum channels detected: $MAX_CHANNELS"

# === STEP 3: Create temp directory ===
rm -rf "$TEMP_DIR"
mkdir -p "$TEMP_DIR"
log "Created temp directory: $TEMP_DIR"

# === STEP 4: Extract channels from each file ===
log "=== Extracting channels from each file ==="
TOTAL_FILES=${#FILES}
CURRENT_FILE=0

for f in $FILES; do
    CURRENT_FILE=$((CURRENT_FILE + 1))
    BASENAME=$(basename "$f" .WAV)
    CHANNELS=$(soxi -c "$f" 2>/dev/null | tr -d '[:space:]')
    
    if [ -z "$CHANNELS" ] || ! [[ "$CHANNELS" =~ ^[0-9]+$ ]]; then
        warn "Skipping $f (invalid or unreadable)"
        continue
    fi
    
    log "Processing [$CURRENT_FILE/$TOTAL_FILES]: $f ($CHANNELS channels)"
    
    ch=1
    while [ "$ch" -le "$CHANNELS" ]; do
        TEMP_OUT="$TEMP_DIR/${BASENAME}_ch$(printf '%02d' $ch).wav"
        
        # Extract specific channel using remix
        sox "$f" "$TEMP_OUT" remix "$ch" 2>/dev/null
        
        if [ $? -ne 0 ]; then
            warn "Failed to extract channel $ch from $f"
        fi
        
        ch=$((ch + 1))
    done
done

# === STEP 5: Concatenate channels by position ===
log ""
log "=== Concatenating channels by position ==="

ch=1
while [ "$ch" -le "$MAX_CHANNELS" ]; do
    # Find all files for this channel
    CHANNEL_FILES=("$TEMP_DIR"/*_ch$(printf '%02d' $ch).wav(N))
    
    if [ ${#CHANNEL_FILES} -eq 0 ]; then
        warn "No files found for channel $ch, skipping"
        ch=$((ch + 1))
        continue
    fi
    
    OUTPUT_FILE="${OUTPUT_PREFIX}$(printf '%02d' $ch).wav"
    FILE_COUNT=${#CHANNEL_FILES}
    
    log "Channel $ch: Found $FILE_COUNT files to concatenate"
    
    # Concatenate using SoX
    sox --combine concatenate $CHANNEL_FILES $OUTPUT_FILE
    
    if [ $? -eq 0 ]; then
        DUR=$(soxi -D "$OUTPUT_FILE" 2>/dev/null | tr -d '[:space:]')
        log "  Created: $OUTPUT_FILE (${DUR:-unknown} seconds)"
    else
        warn "  Failed to create $OUTPUT_FILE"
    fi
    
    ch=$((ch + 1))
done

# === STEP 6: Cleanup ===
log ""
log "=== Cleaning up temporary files ==="
rm -rf "$TEMP_DIR"
log "Removed temp directory"

# === STEP 7: Summary ===
log ""
log "=== Summary ==="
echo "Input files processed: $TOTAL_FILES"
echo "Channels extracted: $MAX_CHANNELS"
echo ""
echo "Output files created:"
ls -lh ${OUTPUT_PREFIX}*.wav 2>/dev/null || echo "  (none)"
echo ""
log "Done!"

# Show total duration per channel
echo ""
echo "Channel durations:"
ch=1
while [ "$ch" -le "$MAX_CHANNELS" ]; do
    OUT="${OUTPUT_PREFIX}$(printf '%02d' $ch).wav"
    if [ -f "$OUT" ]; then
        DUR=$(soxi -D "$OUT" 2>/dev/null | tr -d '[:space:]')
        echo "  Channel $ch: ${DUR:-unknown} seconds"
    fi
    ch=$((ch + 1))
done
