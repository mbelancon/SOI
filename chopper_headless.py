#!/usr/bin/env python
# -*- coding: utf-8 -*-
'''Varredura/Sinal x t sem janela em modo CHOPPER (disco mecanico), sem alterar a interface nem o firmware.
Usa a mesma LockInWindow e os mesmos argumentos de `soi_controller.py --varredura|--sinal-t`, mas forca a
modulacao Chopper (indice 1 do combo) e o numero de furos do anel.
Uso:  python chopper_headless.py --furos 50 --varredura --amostra X --fmin 730 --fmax 4600 --n 15 ...
Feche a interface antes (serial). Ao sair, volta a modulacao salva para Laser (PWM).'''
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'interface'))
args = sys.argv[1:]
furos = 50
if '--furos' in args:
    i = args.index('--furos')
    furos = int(args[i + 1])
    del args[i:i + 2]
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import soi_headless
import soi_controller
Base = soi_controller.LockInWindow


class ChopperWindow(Base):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        cmb = self.cmb_mod
        orig = cmb.setCurrentIndex
        cmb.setCurrentIndex = lambda _i: orig(1)          # o headless pede 0 (Laser): forcamos Chopper
        try:
            self.set_chopper_blades(furos)
        except Exception as e:
            print(f'Aviso: set_chopper_blades({furos}) falhou: {e}', flush=True)


if __name__ == '__main__':
    rc = 1
    try:
        rc = soi_headless.run_headless(args, ChopperWindow)
    finally:
        try:
            soi_controller.QtCore.QSettings('LCTM', 'SOI Controller').setValue('mod_kind', 0)
        except Exception:
            pass
    sys.exit(rc)
