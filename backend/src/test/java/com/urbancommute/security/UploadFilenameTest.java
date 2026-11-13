package com.urbancommute.security;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.*;

class UploadFilenameTest {
    @ParameterizedTest
    @ValueSource(strings={"alpha-synthetic (1).csv", "城市交通 数据 (2).CSV", "my data.json", "café.csv", "_测试.json"})
    void acceptsDisplayNames(String name) { assertThat(UploadFilename.extension(name)).isIn("csv","json"); }
    @ParameterizedTest
    @ValueSource(strings={"../escape.csv", "..\\escape.csv", "a/b.csv", "a\\b.csv", "C:evil.csv", ".hidden.csv", "a..b.csv", "a\n.csv", "a\u0000.csv", "a\u202e.csv", "wrong.exe", " leading.csv", "a.csv ", "a?.csv"})
    void rejectsDangerousOrUnsupportedNames(String name) { assertThatThrownBy(()->UploadFilename.extension(name)).isInstanceOf(OperationFailure.class); }
    @Test void enforcesWholeNameCodePointLengthAndNull() {
        assertThat(UploadFilename.extension("城".repeat(96)+".csv")).isEqualTo("csv");
        assertThatThrownBy(()->UploadFilename.extension("城".repeat(97)+".csv")).isInstanceOf(OperationFailure.class);
        assertThatThrownBy(()->UploadFilename.extension(null)).isInstanceOf(OperationFailure.class);
    }
}
