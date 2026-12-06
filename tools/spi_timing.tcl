# Isolated analysis only. Never sourced by the implementation flow.
set root /layout
set top tt_um_starhopp3r_smolcpu
set rc $::env(RC)
set pvt $::env(PVT)
read_liberty /libpdk/gf180mcu_fd_sc_mcu7t5v0__${pvt}.lib
read_verilog $root/nl/$top.nl.v
link_design $top
read_spef $root/spef/$rc/$top.$rc.spef
read_sdc $root/sdc/$top.sdc
set cpu [get_clocks clk]
set sck [get_ports {uio_out[3]}]
set mosi [get_ports {uio_out[1]}]
set miso [get_ports {uio_in[2]}]
set flash [get_ports {uio_out[0]}]
set ram [get_ports {uio_out[6]}]
# Generic delay numbers below expose routed arrivals; discard their slack.
foreach mode {min_rise max_rise min_fall max_fall} {
    foreach port {sck mosi flash ram} {
        puts "=== generic $port $mode ==="
        report_checks -to [set $port] -path_delay $mode -format full_clock_expanded -digits 5
    }
}
unset_input_delay -clock $cpu $miso
foreach port {mosi sck flash ram} { unset_output_delay -clock $cpu [set $port] }
create_generated_clock -name spi_sck -source [get_ports clk] -edges {2 3 4} $sck
set spi [get_clocks spi_sck]
set_propagated_clock $spi
set_clock_uncertainty -from $cpu -to $spi 0.25
set_clock_uncertainty -from $spi -to $cpu 0.25
puts "=== clocks ==="
report_clock_properties [get_clocks *]
puts "=== gate ==="
report_checks -to [get_pins sck_gate/E] -path_delay min_max -format full_clock_expanded -digits 5
puts "=== internal pulse ==="
report_check_types -min_pulse_width -verbose -digits 5
# 20 ns is only an algebraic probe offset, NOT a bound on external delay.
# Python removes it before reporting allowable external budgets.
set_output_delay -clock $spi 20 $mosi
set_input_delay -clock $spi -clock_fall 20 $miso
puts "=== MOSI ==="
report_checks -to $mosi -path_delay min_max -format full_clock_expanded -digits 5
foreach device {FLASH RAM} {
    puts "=== MISO $device ==="
    set endpoint [get_pins $::env(${device}_D)]
    if {[llength $endpoint] != 1} { error "Missing receive endpoint: $device" }
    report_checks -from $miso -to $endpoint -path_delay min_max -format full_clock_expanded -digits 5
}
unset_input_delay -clock $spi -clock_fall $miso
unset_output_delay -clock $spi $mosi
puts "=== unresolved ==="
check_setup -verbose -unconstrained_endpoints -no_input_delay -generated_clocks
puts "External SPI paths deliberately unbounded: MISO, MOSI, SCK, FLASH_CS, RAM_CS."
exit
