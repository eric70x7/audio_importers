#!/bin/sh

# The name of the recording session
if [ ! -z "${1}" ]; then
  SESSION=${1}
else
  echo "Specify a session name"
  exit
fi

# As far as I can tell:
#
# The QSC stores audio files to
#
# <ssd>/${SESSION}.tmRecord/Track<t>/Region-<r>.wav
#
# where
#
# t is the track number and 
# r is the region number
#
# A new region starts every time you stop and start the recording
#
# This script creates a directory for each region and copys the
# wav files for each track of the region in that directory:
#
# ./Region-<r>/Track<t>.wav
#

if [ ! -d ${SESSION} ]; then
  mkdir $SESSION
else
  echo "Refusing to overwrite existing directory ${SESSION}"
  exit
fi

for f in $(find /Volumes/TM30/${SESSION}.tmRecord -name '*.wav'); do 
  # echo $f; 
  tf=$(echo $f | sed -e "s@/Volumes/TM30/${SESSION}.tmRecord/@@"); 
  od=${SESSION}/$(basename $f .wav); 
  # echo $od; 
  of=$(dirname $tf).wav; 
  # echo $of; 
  if [ ! -d $od ]; then 
    mkdir $od; 
  fi; 
  echo "$f -> $od/$of"
  cp -p $f $od/$of; 
done