import { describe, it, expect } from "vitest";
import { parseVworldSearch } from "./geocode";

const districtOk = {
  response: {
    status: "OK",
    record: { total: "2" },
    result: {
      items: [
        { title: "역삼동", point: { x: "127.0364", y: "37.5009" } },
        { title: "개포동", point: { x: "127.0561", y: "37.4784" } },
      ],
    },
  },
};

const addressOk = {
  response: {
    status: "OK",
    record: { total: "1" },
    result: {
      items: [{ address: { road: "테헤란로 123", parcel: "역삼동 1-2" }, point: { x: "127.03", y: "37.50" } }],
    },
  },
};

describe("parseVworldSearch", () => {
  it("district: title·좌표·kind 매핑(y=위도, x=경도, 문자열→number)", () => {
    const r = parseVworldSearch(districtOk, "district");
    expect(r).toEqual([
      { name: "역삼동", lat: 37.5009, lon: 127.0364, kind: "district" },
      { name: "개포동", lat: 37.4784, lon: 127.0561, kind: "district" },
    ]);
  });

  it("address: road 우선, kind=address", () => {
    const r = parseVworldSearch(addressOk, "address");
    expect(r).toEqual([{ name: "테헤란로 123", lat: 37.5, lon: 127.03, kind: "address" }]);
  });

  it("address: road 없으면 parcel 폴백", () => {
    const j = { response: { status: "OK", result: { items: [{ address: { parcel: "역삼동 1-2" }, point: { x: "127", y: "37" } }] } } };
    expect(parseVworldSearch(j, "address")[0].name).toBe("역삼동 1-2");
  });

  it("NOT_FOUND → 빈 배열", () => {
    expect(parseVworldSearch({ response: { status: "NOT_FOUND", record: { total: "0" } } }, "district")).toEqual([]);
  });

  it("ERROR → throw(상위 route가 처리)", () => {
    expect(() =>
      parseVworldSearch({ response: { status: "ERROR", error: { code: "401", text: "bad key" } } }, "district"),
    ).toThrow(/bad key|ERROR/);
  });

  it("예상 밖/빈 응답 → 빈 배열(크래시 금지)", () => {
    expect(parseVworldSearch({}, "district")).toEqual([]);
    expect(parseVworldSearch(null, "address")).toEqual([]);
  });

  it("좌표 결측 item은 건너뜀", () => {
    const j = { response: { status: "OK", result: { items: [{ title: "x" }] } } };
    expect(parseVworldSearch(j, "district")).toEqual([]);
  });
});
