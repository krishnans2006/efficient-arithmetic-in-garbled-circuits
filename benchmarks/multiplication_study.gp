# Run from a results directory containing the study's CSVs.
set terminal svg size 1080,470 font "Helvetica,20" background rgb "white" noenhanced
set datafile separator ","
set border 3 back lw 1 lc rgb "#7f8b94"
set tics out nomirror tc rgb "#25333e" scale 0.45
set grid ytics back lc rgb "#dce2e6"
set style fill solid 1.0 noborder
set boxwidth 0.62 absolute
set key left top Left reverse samplen 1.5 spacing 1 font "Helvetica,17"
teal="#087977"
blue="#3967a3"
gold="#bf791c"
purple="#925882"
gray="#9aa8b5"
dark="#25333e"
set xlabel "Word width (bits)"
set xtics 2,1,8
set xrange [1.45:8.55]
set yrange [0:*]
set output "multiplication-material.svg"
set multiplot layout 1,2 margins 0.115,0.975,0.24,0.96 spacing 0.14,0
set ylabel "Garbled material (KiB)"
# Draw cumulative heights, largest first. Each visible segment has its own byte count.
plot "material.csv" using "k":(column("material_bytes")/1024.) w boxes lc rgb purple title "Output decoding", \
     "" using "k":((column("material_bytes")-column("decoding"))/1024.) w boxes lc rgb gold title "Join differences", \
     "" using "k":((column("markers")+column("initial_labels")+column("controls"))/1024.) w boxes lc rgb blue title "Switch controls", \
     "" using "k":((column("markers")+column("initial_labels"))/1024.) w boxes lc rgb teal title "Initial labels", \
     "" using "k":(column("markers")/1024.) w boxes lc rgb gray title "Wire markers"
set ylabel "Input OT payload (KiB)"
plot "material.csv" using "k":(column("ot_bytes")/1024.) w boxes lc rgb blue title "Replies", \
     "" using "k":(column("ot_request")/1024.) w boxes lc rgb teal title "Requests"
unset multiplot
unset output

set output "offset-reuse.svg"
set multiplot layout 1,2 margins 0.115,0.975,0.24,0.96 spacing 0.14,0
set xrange [1.8:8.2]
set logscale y 10
set yrange [0.006:25]
set ytics ("0.01" 0.01, "0.1" 0.1, "1" 1, "10" 10)
set ylabel "Evaluation time (s, log scale)"
set key left top
plot "offset-summary.csv" using "k":(column("ordinary_ms")/1000.):(column("ordinary_q1_ms")/1000.):(column("ordinary_q3_ms")/1000.) w yerrorlines lw 2.5 pt 7 lc rgb blue title "Recompute", \
     "" using "k":(column("cached_ms")/1000.):(column("cached_q1_ms")/1000.):(column("cached_q3_ms")/1000.) w yerrorlines lw 2.5 pt 5 lc rgb teal title "Reuse"
unset logscale y
set ytics autofreq
set yrange [0:*]
set xrange [1.45:8.55]
set ylabel "Peak cache allocation (MiB)"
plot "offset-summary.csv" using "k":(column("cache_peak_bytes")/1048576.) w boxes lc rgb teal notitle
unset multiplot
unset output

set output "dot-material.svg"
set multiplot layout 1,2 margins 0.115,0.975,0.24,0.96 spacing 0.14,0
set logscale x 2
set xtics ("1" 1,"2" 2,"4" 4,"8" 8)
set xrange [0.92:8.7]
set xlabel "Terms in dot product"
do for [j=1:2] {
    width=4*j
    if (j==2) { unset key }
    set ylabel sprintf("%d-bit garbled material (KiB)",width)
    plot "dot-material.csv" every 2::0 using (column("width")==width ? column("terms") : 1/0):(column("material_bytes")/1024.) w linespoints lw 2.5 pt 7 lc rgb blue title "Convert after each operation", \
         "" every 2::1 using (column("width")==width ? column("terms") : 1/0):(column("material_bytes")/1024.) w linespoints lw 2.5 pt 5 lc rgb teal title "Convert once"
}
unset multiplot
unset output

unset logscale x
set terminal svg size 760,425 font "Helvetica,18" background rgb "white" noenhanced
set output "short-multiplication-join-width.svg"
set key top left Left reverse samplen 2
set xlabel "Operand width k (bits)"
set ylabel "Join width (bits)"
set xrange [1.75:8.25]
set xtics 2,1,8
set yrange [0:34]
set ytics 0,5,30
set trange [2:8]
set parametric
plot t,4*t-1 with lines lw 2.5 dt 2 lc rgb dark title "Predicted: 4k − 1", \
     "join-validation.csv" using "k":"observed" with points pt 7 ps 1.5 lc rgb teal title "Measured short multiplication"
unset output
