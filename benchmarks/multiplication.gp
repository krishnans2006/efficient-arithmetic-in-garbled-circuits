# Run in a result directory: gnuplot ../../multiplication.gp
set terminal svg size 920,420 font 'sans-serif,12'
set output 'multiplication.svg'
set datafile separator ','
set multiplot layout 1,2 title 'Multiplication in the plaintext short emulator'
set xlabel 'Operand width k (bits)'
set xtics 1
set grid ytics
set key top left
set linetype 1 lc rgb '#14675b' pt 7 lw 2
set linetype 2 lc rgb '#94501d' pt 5 lw 2
set ylabel 'Joined bits'
plot for [op in 'short_mul binary_mul_roundtrip'] 'summary.csv' using (strcol(1) eq op ? column('k') : 1/0):(column('joined_bits')) with linespoints title (op eq 'short_mul' ? 'Short inputs' : 'Binary round trip')
set ylabel 'Median plaintext solve time (ms, log scale)'
set logscale y
set format y '%g'
plot for [op in 'short_mul binary_mul_roundtrip'] 'summary.csv' using (strcol(1) eq op ? column('k') : 1/0):(column('solve_median_ms')) with linespoints title (op eq 'short_mul' ? 'Short inputs' : 'Binary round trip')
unset multiplot
