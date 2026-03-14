BINARY  := importer$(shell go env GOEXE)
GOFLAGS := -trimpath

.PHONY: build test clean tidy

build:
	go build $(GOFLAGS) -o $(BINARY) .

test:
	go test -v ./...

tidy:
	go mod tidy

clean:
	rm -f importer importer.exe
