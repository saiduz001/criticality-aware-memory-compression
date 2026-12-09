`timescale 1ns/1ps
module tb_bdi;
    parameter N = 4000;
    reg clk = 0, rst = 1;
    always #2.5 clk = ~clk;                    // 200 MHz test clock
    reg  [3:0]   enc_m  [0:N-1];
    reg  [31:0]  mask_m [0:N-1];
    reg  [511:0] pay_m  [0:N-1];
    reg  [511:0] exp_m  [0:N-1];
    reg          in_valid = 0;
    reg  [3:0]   in_enc = 0;
    reg  [31:0]  in_mask = 0;
    reg  [511:0] in_payload = 0;
    wire         out_valid;
    wire [511:0] out_line;
    integer i, k = 0, errors = 0;
    bdi_decomp dut (.clk(clk), .rst(rst), .in_valid(in_valid), .in_enc(in_enc),
                    .in_mask(in_mask), .in_payload(in_payload),
                    .out_valid(out_valid), .out_line(out_line));
    initial begin
        $readmemh("vec_enc.hex", enc_m);  $readmemh("vec_mask.hex", mask_m);
        $readmemh("vec_pay.hex", pay_m);  $readmemh("vec_exp.hex", exp_m);
        repeat (2) @(posedge clk);
        rst <= 0;
        for (i = 0; i < N; i = i + 1) begin   // one line per clock (fully pipelined)
            @(posedge clk);
            in_valid <= 1; in_enc <= enc_m[i]; in_mask <= mask_m[i]; in_payload <= pay_m[i];
        end
        @(posedge clk) in_valid <= 0;
        repeat (4) @(posedge clk);
        $display("BDI decompressor test: %0d lines checked, %0d errors", k, errors);
        if (errors == 0 && k == N) $display("PASS"); else $display("FAIL");
        $finish;
    end
    always @(posedge clk) if (out_valid) begin
        if (out_line !== exp_m[k]) begin
            errors = errors + 1;
            if (errors < 5) $display("mismatch at line %0d (enc %0d)", k, enc_m[k]);
        end
        k = k + 1;
    end
endmodule
