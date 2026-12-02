# Run in the result directory with gnuplot ../../garbled_shorts.gp
set terminal svg size 1100,730 font "Helvetica,13" background rgb "white" noenhanced
set datafile separator ","
f = 'summary.csv'
stats f using (column("k")) nooutput
width = int(STATS_max)
stats f using (column("samples")) nooutput
trials = int(STATS_min)
stats f using (column("session_p25_ms")) nooutput
ymin = 10**floor(log10(STATS_min))
stats f using (column("session_p75_ms")) nooutput
ymax = 10**ceil(log10(STATS_max))
array ops[4] = ["add", "subtract", "scale", "multiply"]
array names[4] = ["Addition", "Subtraction", "Public scaling ×3", "Multiplication"]
array colors[4] = ["#007A75", "#4163A1", "#996200", "#99436B"]
array last[4]
do for [i=1:4] {
    stats f using (strcol(1) eq ops[i] && column("k") == width ? column("session_median_ms") : 1/0) nooutput
    last[i] = STATS_mean
}
set border 3 back lc rgb "#88939E"
set tics out nomirror textcolor rgb "#394956" scale 0.5
set grid ytics back lw 1 lc rgb "#DCE3E7"
set key off
set logscale y 10
set format y "%g"
set xrange [0.8:width+0.2]
set xtics 1,1,width
set yrange [ymin:ymax]
set output "latency.svg"
set multiplot layout 2,2 rowsfirst margins 0.095,0.968,0.125,0.825 spacing 0.095,0.15
set label 90 "End-to-end latency of garbled short arithmetic" at screen 0.047,0.945 front font "Helvetica Bold,24" tc rgb "#172F40"
set label 91 sprintf("Real OT with word inputs and a decoded word output   ·   %d trials per width   ·   shaded bands show the interquartile range", trials) at screen 0.047,0.893 front font "Helvetica,13" tc rgb "#475C6A"
set label 92 "One local session per trial. All panels use the same logarithmic time scale." at screen 0.047,0.032 front font "Helvetica,11" tc rgb "#506472"
do for [i=1:4] {
    set title sprintf("%s   ·   %.2f s at %d bits", names[i], last[i]/1000., width) offset 0,-0.1 font "Helvetica Bold,15" tc rgb colors[i]
    if (i==1 || i==3) {set ylabel "Session time (ms)"} else {unset ylabel}
    if (i>2) {set xlabel "Word width (bits)"} else {unset xlabel}
    plot f using (strcol(1) eq ops[i] ? column("k") : 1/0):(column("session_p25_ms")):(column("session_p75_ms")) with filledcurves fs transparent solid 0.24 noborder lc rgb colors[i], \
         f using (strcol(1) eq ops[i] ? column("k") : 1/0):(column("session_median_ms")) with linespoints lw 2.7 pt 7 ps 0.78 lc rgb colors[i]
    if (i==1) {unset label 90; unset label 91; unset label 92}
}
unset multiplot
unset output

set terminal svg size 1160,595 font "Helvetica,13" background rgb "white" noenhanced
set output "multiplication-costs.svg"
set multiplot layout 1,2 margins 0.082,0.975,0.17,0.77 spacing 0.112,0
set label 90 "Where multiplication spends time and bytes" at screen 0.043,0.937 front font "Helvetica Bold,24" tc rgb "#172F40"
set label 91 "Both operands enter as words, pass through masked shorts, and leave as one decoded word." at screen 0.043,0.865 front font "Helvetica,13" tc rgb "#475C6A"
set label 92 "Local duplex pipe. Byte counts exclude transport headers and the shared circuit description." at screen 0.043,0.035 font "Helvetica,11" tc rgb "#506472"
set key left top Left reverse samplen 1.7 spacing 1.1 font "Helvetica,11" opaque
set yrange [*:*]
set xlabel "Word width (bits)"
set ylabel "Median time (ms, log scale)"
set title "Runtime by phase" font "Helvetica Bold,16" tc rgb "#172F40"
set style line 1 lc rgb "#74808D" lw 2.5 pt 5 ps 0.8
set style line 2 lc rgb "#3367A2" lw 2.5 pt 7 ps 0.8
set style line 3 lc rgb "#AC6200" lw 2.5 pt 9 ps 0.9
set style line 4 lc rgb "#983C68" lw 2.5 pt 13 ps 0.9
mx(op, k) = op eq "multiply" ? k : 1/0
plot f using (mx(strcol(1), column("k"))):(column("build_median_ms")) with linespoints ls 1 title "Build circuit", \
     f using (mx(strcol(1), column("k"))):(column("garble_median_ms")) with linespoints ls 2 title "Garble", \
     f using (mx(strcol(1), column("k"))):(column("ot_median_ms")) with linespoints ls 3 title "Input OT", \
     f using (mx(strcol(1), column("k"))):(column("evaluate_median_ms")) with linespoints ls 4 title "Evaluate & decode"
unset label 90
unset label 91
unset label 92
set ylabel "Payload (KiB, log scale)"
set title "Communication by component" font "Helvetica Bold,16" tc rgb "#172F40"
plot f using (mx(strcol(1), column("k"))):(column("payload_bytes")/1024.) with linespoints lw 3 pt 7 lc rgb "#172F40" title "Total", \
     f using (mx(strcol(1), column("k"))):((column("ot_request_bytes")+column("ot_reply_bytes"))/1024.) with linespoints lw 2.5 dt 2 pt 6 lc rgb "#AC6200" title "Input OT, both directions", \
     f using (mx(strcol(1), column("k"))):(column("material_bytes")/1024.) with linespoints ls 2 title "Garbled material"
unset multiplot
unset output
