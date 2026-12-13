// 探针D：符号几何普查（不写画布）。每颗器件取 name / libraryUuid / 本体 bbox / 引脚相对坐标
const LCSC = {
  U_MCU: 'C14877',      // ATMEGA328P-AU
  U_USB: 'C84681',      // CH340C
  U_LDO: 'C2891839',    // AMS1117-3.3
  C_100N: 'C1591',      // CL10B104KB8NNNC
  C_10U: 'C2922480',    // CL21A106KAYNNNE 10uF
  C_22P: 'C105620',     // CC0603JRNPO9BN220
  R_10K: 'C25804',
  R_1K: 'C21190',
  R_22R: 'C23345',
  R_5K1: 'C23186',
  LED_G: 'C12624',      // KT-0603G
  LED_Y: 'C2287',       // KT-0603Y
  HDR_8: 'C492407',
  HDR_6: 'C492405',
  HDR_10: 'C492409',
  HDR_2X3: 'C41355731',
  XTAL: 'C2449895',     // ECS-160-18-5PXEN-TR 16MHz 2P
  TYPEC: 'C9900216560', // Type-C-16P
  D_SS14: 'C9900014631',
  SW: 'C318884',
};

const out = { tag: 'probeD', devs: {}, errs: [] };
for (const [key, lcsc] of Object.entries(LCSC)) {
  try {
    const dev = await eda.lib_Device.getByLcscIds(lcsc);
    if (!dev) { out.errs.push([key, lcsc, 'NOT_FOUND']); continue; }
    const symUuid = dev.symbolUuid || (dev.symbol && dev.symbol.uuid);
    const libUuid = dev.libraryUuid || (dev.symbol && dev.symbol.libraryUuid);
    const SB = eda.lib_Symbol || eda.LIB_Symbol; const geo = await SB.getGeometry(symUuid, libUuid);
    out.devs[key] = {
      lcsc,
      name: dev.name,
      libraryUuid: libUuid,
      symbolUuid: symUuid,
      bbox: geo ? geo.bodyBBox || geo.bBox || geo.bbox : null,
      geoKeys: geo ? Object.keys(geo) : null,
      pins: geo && geo.pins ? geo.pins.map(p => ({ n: p.number || p.pinNumber, name: p.name || p.pinName, x: p.x, y: p.y, side: p.side })) : null,
    };
  } catch (e) {
    out.errs.push([key, lcsc, String(e && e.message)]);
  }
}
return out;
