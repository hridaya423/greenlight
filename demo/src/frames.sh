#!/bin/bash
# usage: frames.sh <total_frames> <outdir>
N=$1; OUT=$2; rm -rf $OUT; mkdir -p $OUT; P=6; C=$(( (N + P - 1) / P ))
for k in $(seq 0 $((P-1))); do a=$((k*C)); b=$(( (k+1)*C )); [ $b -gt $N ] && b=$N; python3 render.py $a $b $OUT & done; wait
ls $OUT | wc -l
