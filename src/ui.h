#pragma once
#include <Arduino.h>

/// Interface com o usuário: telas, menus e calibração.
///
/// Teclas na tela principal:
///   A (SET)      edita tensão e corrente (fluxo do código original)
///   B (SHOW)     mostra os valores ajustados
///   C (POWER)    liga / desliga as saídas (relés) e mostra os valores medidos
///   D (SETTINGS) contraste, calibração, horas ligado e programas no tempo
namespace Ui
{
    void init(uint32_t now);
    void onKey(char key, uint32_t now);
    /// @brief Chamar no loop principal.
    void tick(uint32_t now);
    /// @brief Chamar a cada quadro novo do ADC (médias da calibração).
    void onFrame();
}
