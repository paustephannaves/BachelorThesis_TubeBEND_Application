QUANTITIES = {"F_D": "Dornaxialkraft", "F_G": "Gleitschienen-Querkraft", "K": "Kinematik (Achsbewegungen)"}
CHAINS = {"DAQ": "externe Kraftmesskette", "SPS": "Maschinensteuerung", "Setup": "deklarierter Sollwert"}
SOSA_OBSERVES = ["MandrelSensor", "PressureDieLateral1", "PressureDieLateral2", "PositionEncoders"]
ACTUATABLE = ["K"]
CHANNELS = {
    "MandrelSensor": ("F_D", "DAQ", "Dornkraft-Sensor"),
    "MandrelLoad": ("F_D", "SPS", "Dorn-Motorlast"),
    "PressureDieLateral1": ("F_G", "DAQ", "Gleitschiene quer 1"),
    "PressureDieLateral2": ("F_G", "DAQ", "Gleitschiene quer 2"),
    "BendDieLateralLoad": ("F_G", "SPS", "Biegeform-seitlich-Motorlast"),
    "PositionEncoders": ("K", "SPS", "Positionsgeber der Achsen"),
}
RELATIONS = {
    "Z1": ("Dornkraft-Sensor ≈ a + g · Dorn-Motorlast (Redundanz)", ["MandrelSensor", "MandrelLoad"], False),
    "Z2": ("Gleitschiene L1+L2 ≈ a + g · Biegeform-Last (Redundanz)",
           ["PressureDieLateral1", "PressureDieLateral2", "BendDieLateralLoad"], False),
    "Z3": ("Kinematik = Setup (Collet-Faktor, Dornrückzug, Boost)", ["PositionEncoders"], True),
    "Z5_MandrelSensor": ("Nullpunkt Dornkraft-Sensor im Band", ["MandrelSensor"], False),
    "Z5_MandrelLoad": ("Nullpunkt Dorn-Motorlast im Band", ["MandrelLoad"], False),
    "Z5_PressureDieLateral1": ("Nullpunkt Gleitschiene quer 1 im Band", ["PressureDieLateral1"], False),
    "Z5_PressureDieLateral2": ("Nullpunkt Gleitschiene quer 2 im Band", ["PressureDieLateral2"], False),
    "Z5_BendDieLateralLoad": ("Nullpunkt Biegeform-Last im Band", ["BendDieLateralLoad"], False),
    "Z7_FD_DAQ": ("Dornkraft-Niveau (Sensor) im Konfigurationsband", ["MandrelSensor"], True),
    "Z7_FD_SPS": ("Dornkraft-Niveau (Motorlast) im Konfigurationsband", ["MandrelLoad"], True),
    "Z7_FG_DAQ": ("Gleitschienenkraft L1+L2 im Konfigurationsband",
                  ["PressureDieLateral1", "PressureDieLateral2"], True),
    "Z7_FG_SPS": ("Biegeform-Last-Niveau im Konfigurationsband", ["BendDieLateralLoad"], True),
}
PROCESS_CAUSES = {
    "P_KinematicSetup": ("kinematische Einstellabweichung", ["K", "F_D", "F_G"], ["Z3"]),
    "P_MandrelForce": ("reale Änderung der Dornkraft", ["F_D"], ["Z7_FD_DAQ", "Z7_FD_SPS"]),
    "P_PressureDieForce": ("reale Änderung der Gleitschienen-Querkraft", ["F_G"], ["Z7_FG_DAQ", "Z7_FG_SPS"]),
}
SENSOR_MUST = {}
