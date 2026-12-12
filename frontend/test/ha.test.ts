import { describe, expect, it } from "vitest";
import { watchforDeviceKind } from "../src/ha";

describe("watchforDeviceKind", () => {
  it("reads the registry identifier, not the translated model", () => {
    expect(watchforDeviceKind({ identifiers: [["watchfor", "org_42"]] })).toBe("org");
    expect(watchforDeviceKind({ identifiers: [["watchfor", "monitor_7"]] })).toBe("monitor");
    expect(watchforDeviceKind({ identifiers: [["watchfor", "host_3"]] })).toBe("host");
    expect(watchforDeviceKind({ identifiers: [["zha", "monitor_7"]] })).toBeNull();
    expect(watchforDeviceKind({ identifiers: [] })).toBeNull();
    expect(watchforDeviceKind(undefined)).toBeNull();
  });
});
