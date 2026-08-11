import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import App from "../App";

describe("App", () => {
  it("renders the home page heading", () => {
    render(<App />);
    expect(
      screen.getByRole("heading", { name: "수능 수학 문항·해설 검수 데모" }),
    ).toBeInTheDocument();
  });
});
