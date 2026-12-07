# Simulador do firmware (precisa do simavr compilado: https://github.com/buserror/simavr)
SIMAVR ?= $(HOME)/tools/simavr/simavr
SIMAVR_LIB ?= $(firstword $(wildcard $(SIMAVR)/obj-*/libsimavr.a))
FIRMWARE ?= ../.pio/build/uno/firmware.elf

CFLAGS += -O2 -Wall -Wextra -I$(SIMAVR)/sim -I$(SIMAVR)/sim/avr

sim: sim.c
	$(CC) $(CFLAGS) -o $@ $< $(SIMAVR_LIB) -lelf -lm

# Roda todos os roteiros de teste
test: sim
	@fail=0; for t in tests/*.txt; do \
		echo "=== $$t"; ./sim $(FIRMWARE) $$t || fail=1; \
	done; exit $$fail

clean:
	rm -f sim

.PHONY: test clean
